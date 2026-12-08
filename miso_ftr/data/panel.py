"""Build monthly pilot-compatible inputs and gross prompt BUY target profits."""
import argparse
import hashlib
import io
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
from scipy import sparse
from openpyxl import load_workbook

from run_analysis import peak_mask

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / 'work/monthly'
TABLES = ROOT / 'research'
HOURS = [f'HE{i}' for i in range(1, 25)]
MANIFEST = pd.read_csv(ROOT / 'DATA_MANIFEST.csv').set_index('key')


def report(key):
    entry = MANIFEST.loc[key]
    path = ROOT / entry.local_path
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != entry.sha256:
            raise ValueError(f'Unexpected input bytes: {path}')
    return path


def mcc_tables(archive):
    for member in archive.namelist():
        if member.endswith('.zip'):
            with ZipFile(io.BytesIO(archive.read(member))) as inner:
                yield from mcc_tables(inner)
        elif member.endswith('.xlsx'):
            book = load_workbook(io.BytesIO(archive.read(member)), read_only=True, data_only=True)
            try:
                rows = book['DA'].values
                header = next(rows)
                yield pd.DataFrame.from_records((r for r in rows if r[3] == 'MCC'), columns=header)
            finally:
                book.close()
        elif member.lower().endswith('.csv'):
            with archive.open(member) as stream:
                frame = pd.read_csv(stream, usecols=['MARKET_DAY', 'NODE', 'VALUE', *HOURS],
                                    thousands=',', low_memory=False)
            yield frame.loc[frame.VALUE == 'MCC'].copy()


def complete_april(prices):
    sources = pd.read_csv(TABLES / 'april-sources.csv')
    checks = []
    for row in sources.itertuples():
        path = ROOT / row.local_path
        with path.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != row.sha256:
                raise ValueError(path)
        raw = pd.read_csv(path, skiprows=4, thousands=',')
        daily = raw.loc[raw.Value.eq('MCC')].set_index('Node', verify_integrity=True)
        daily = daily[[f'HE {h}' for h in range(1, 25)]].T.astype(float)
        bulk = prices.loc[row.expected_start]
        daily.index = bulk.index
        daily = daily.reindex(columns=bulk.columns)
        diff = (daily - bulk).abs()
        if daily.isna().any().any() or diff.count().sum() == 0 or diff.max().max() > 1e-8:
            raise ValueError(f'Conflicting or incomplete daily MCC: {path}')
        checks.append(dict(day=row.expected_start, compared=diff.count().sum(),
                           max_error=diff.max().max(), filled=bulk.isna().sum().sum()))
        prices.loc[bulk.index] = bulk.fillna(daily)
    pd.DataFrame(checks).to_csv(TABLES / 'april-gap-checks.csv', index=False)


def cache_prices(year):
    keys = [f'lmp-{year}'] if year == 2020 else [f'lmp-{year}-Q{q}' for q in range(1, 5)]
    seen = set()
    for key in keys:
        with ZipFile(report(key)) as archive:
            for frame in mcc_tables(archive):
                dates = pd.to_datetime(frame.MARKET_DAY)
                frame['day'] = dates
                for month, rows in frame.groupby(dates.dt.to_period('M')):
                    if month.year != year or month in seen:
                        raise ValueError(f'Unexpected or overlapping month {month}')
                    seen.add(month)
                    daily = rows.set_index(['day', 'NODE'])[HOURS].apply(pd.to_numeric, errors='raise')
                    wide = daily.unstack('NODE')
                    nodes = wide.columns.levels[1]
                    wide = wide.reindex(columns=pd.MultiIndex.from_product([HOURS, nodes]))
                    expected = pd.date_range(month.start_time, periods=month.days_in_month)
                    if not wide.index.equals(expected):
                        raise ValueError(f'Missing MCC date in {month}')
                    idx = pd.date_range(month.start_time, periods=24 * len(expected), freq='h')
                    values = wide.to_numpy(dtype='float64').reshape(len(idx), len(nodes))
                    prices = pd.DataFrame(values, index=idx, columns=nodes)
                    if str(month) == '2023-04':
                        complete_april(prices)
                    prices.to_pickle(WORK / f'{month}-mcc.pkl')
                print('MCC', key, len(seen), flush=True)
    if len(seen) != 12:
        raise ValueError(year)


def cache_constraints(year):
    raw = pd.read_csv(report(f'bc-{year}'), skiprows=2, dtype=str)
    dates = pd.to_datetime(raw['Market Date'], format='%m/%d/%Y', errors='coerce')
    data = raw.loc[dates.notna()].copy()
    data['time'] = dates.loc[data.index] + pd.to_timedelta(data['Hour of Occurrence'].astype(int)-1, unit='h')
    data['mu'] = data['Shadow Price'].str.replace(r'[$,)]', '', regex=True).str.replace('(', '-', regex=False).astype(float)
    blank = data.Constraint_ID.isna()
    data = data.loc[~blank]
    duplicates = data.duplicated(['time', 'Constraint_ID'], keep=False)
    for month, rows in data.groupby(data.time.dt.to_period('M')):
        ids, labels = pd.factorize(rows.Constraint_ID, sort=True)
        hour = (rows.time - month.start_time) // pd.Timedelta(hours=1)
        matrix = sparse.csr_matrix((rows.mu.to_numpy(), (hour, ids)), shape=(month.days_in_month*24, len(labels)))
        matrix.eliminate_zeros()
        sparse.save_npz(WORK / f'{month}-mu.npz', matrix)
        np.save(WORK / f'{month}-ids.npy', labels.to_numpy(dtype=str))
    return dict(year=year, rows=len(data), blank_ids_excluded=int(blank.sum()), duplicate_rows_summed=int(duplicates.sum()))


def prompt_tables(archive, month):
    names = {Path(name).name: name for name in archive.namelist()}
    for name, path in names.items():
        if name.endswith('.zip'):
            with ZipFile(io.BytesIO(archive.read(path))) as inner:
                yield from prompt_tables(inner, month)
        if not name.startswith('MarketResults_'):
            continue
        with archive.open(path) as stream:
            awards = pd.read_csv(stream, dtype={'FTRID': str, 'MarketParticipant': str})
        starts = pd.to_datetime(awards.StartDate, format='%m/%d/%Y')
        ends = pd.to_datetime(awards.EndDate, format='%m/%d/%Y')
        mask = starts.eq(month.start_time) & ends.eq(month.end_time.normalize())
        if mask.any():
            product = name.removeprefix('MarketResults_')
            with archive.open(names['SourceSinkShadowPrices_' + product]) as stream:
                shadow = pd.read_csv(stream).set_index(['SourceSink', 'Class']).ShadowPrice
            yield awards.loc[mask].copy(), shadow, product


def panel(month):
    mcc = pd.read_pickle(WORK / f'{month}-mcc.pkl')
    peak = peak_mask(mcc.index)
    with ZipFile(report(f'ftr-{month}')) as archive:
        (awards, shadow, product), = prompt_tables(archive, month)
    source = shadow.reindex(pd.MultiIndex.from_frame(awards[['Source','Class']])).to_numpy()
    sink = shadow.reindex(pd.MultiIndex.from_frame(awards[['Sink','Class']])).to_numpy()
    errors = np.abs(source - sink - awards.ClearingPrice.to_numpy())
    if not np.isfinite(errors).all() or errors.max() > 0.005001:
        raise ValueError(f'{month} auction identity error {errors.max()}')
    eligible = awards.query("HedgeType == 'OBL' and Category == 'PTP' and Type == 'BUY' and MW > 0")
    parts = []
    nodal = {}
    for label, group in eligible.groupby('Class'):
        mask = {'Peak': peak, 'Off-peak': ~peak}[label]
        hours = int(mask.sum())
        total = mcc.loc[mask].sum(min_count=hours)
        auction = -shadow.xs(label, level='Class')
        nodal[label] = (total - auction.reindex(total.index)) / hours
        target = group.Sink.map(total) - group.Source.map(total)
        part = group.loc[target.notna()].copy()
        part['auction_label'] = str(month)
        part['product'] = product
        part['hours'] = hours
        part['target_per_mw'] = target.loc[part.index]
        net = part.target_per_mw - part.ClearingPrice
        part['profit_per_mwh'] = net / hours
        part['target_profit_dollars'] = net * part.MW
        parts.append(part)
    matched = pd.concat(parts, ignore_index=True)
    matched.to_pickle(WORK / f'{month}-awards.pkl')
    pd.DataFrame(nodal).to_pickle(WORK / f'{month}-nodal.pkl')
    volume = (matched.hours * matched.MW).sum()
    profit = matched.target_profit_dollars.sum()
    return dict(month=str(month), eligible=len(eligible), awards=len(matched), eligible_mw=eligible.MW.sum(),
                mw=matched.MW.sum(), paths=matched.groupby(['Source','Sink','Class']).ngroups,
                hours_weighted=volume, target_profit=profit, mw_hour_profit=profit/volume,
                mw_weighted_profit=np.average(matched.profit_per_mwh, weights=matched.MW),
                max_price_error=errors.max())


def reconcile(summary):
    pilot = pd.read_pickle(ROOT / 'work/v0.1-reproduction/buy_panel.pkl')
    pilot = pilot.loc[pilot.prompt].set_index('FTRID', verify_integrity=True)
    old = pd.read_csv(ROOT / 'results/prompt_summary.csv')
    new = summary[summary.month.str.startswith('2024')].reset_index(drop=True)
    comparison = new[['month']].copy()
    for col in ['awards', 'paths', 'mw', 'hours_weighted', 'target_profit', 'mw_hour_profit']:
        comparison[col + '_delta'] = new[col] - old[col]
    for i, month in enumerate(new.month):
        current = pd.read_pickle(WORK / f'{month}-awards.pkl').set_index('FTRID', verify_integrity=True)
        previous = pilot[pilot.StartDate.eq(pd.Timestamp(month))]
        common = current.loc[previous.index]
        for col in ['Source', 'Sink', 'Class', 'MW', 'hours', 'ClearingPrice']:
            if not common[col].equals(previous[col]):
                raise ValueError(f'Changed {col} for a pilot award in {month}')
        extra = current.loc[~current.index.isin(previous.index)]
        if len(extra) and not (month == '2024-04' and extra.Class.eq('Off-peak').all()
                               and (extra.Source.eq('NSP.CEDARFAL') | extra.Sink.eq('NSP.CEDARFAL')).all()):
            raise ValueError(f'Unexpected additional awards in {month}')
        comparison.loc[i, 'recovered_profit'] = extra.target_profit_dollars.sum()
        comparison.loc[i, 'common_profit_delta'] = (common.target_profit_dollars - previous.target_profit_dollars).sum()
    comparison.to_csv(TABLES / 'prompt-reconciliation.csv', index=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--years', nargs='+', type=int, default=list(range(2020, 2026)))
    parser.add_argument('--use-cached-mcc', action='store_true')
    args = parser.parse_args()
    WORK.mkdir(exist_ok=True, parents=True)
    for year in args.years:
        if not args.use_cached_mcc:
            cache_prices(year)
        audit = cache_constraints(year)
        pd.DataFrame([audit]).to_csv(WORK / f'{year}-constraints.csv', index=False)
        if year > 2020:
            summary = pd.DataFrame(panel(month) for month in pd.period_range(f'{year}-01', periods=12, freq='M'))
            summary.to_csv(WORK / f'{year}-summary.csv', index=False)
            print(year, summary.awards.sum(), summary.target_profit.sum(), flush=True)
    if all((WORK / f'{y}-summary.csv').exists() for y in range(2021, 2026)):
        combined = pd.concat(pd.read_csv(WORK / f'{y}-summary.csv') for y in range(2021, 2026))
        combined.to_csv(TABLES / 'prompt-60.csv', index=False)
        reconcile(combined)
    if all((WORK / f'{y}-constraints.csv').exists() for y in range(2020, 2026)):
        pd.concat(pd.read_csv(WORK / f'{y}-constraints.csv') for y in range(2020, 2026)).to_csv(
            TABLES / 'constraint-years.csv', index=False)


if __name__ == '__main__':
    main()
