"""Download the public Binance data the backtest needs (no account or API key required).

    python download_data.py                          # 2020-01 to 2026-11, about 200 MB of downloads
    python download_data.py --start 2020-01 --end 2026-12

Source: https://data.binance.vision, BTCUSDT USDT-M perpetual, 1-minute candles and funding rates (monthly files).
Writes data/BTCUSDT_1m.npz and data/BTCUSDT_funding.csv next to this script's parent folder.
"""
import argparse
import io
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

BASE = "https://data.binance.vision/data/futures/um/monthly"
DATA = Path(__file__).resolve().parent.parent / "data"


def fetch(url):
    """Rows of the single CSV inside a zip, with or without a header line."""
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                raw = r.read()
            break
        except Exception as e:
            if attempt == 3:
                raise SystemExit(f"Download failed: {url}\n{e}")
            time.sleep(2 * (attempt + 1))
    z = zipfile.ZipFile(io.BytesIO(raw))
    text = z.read(z.namelist()[0])
    header = None if text[:1].isdigit() else 0
    return pd.read_csv(io.BytesIO(text), header=header)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", default="2020-01", help="first month, YYYY-MM")
    ap.add_argument("--end", default="2026-11", help="last complete month, YYYY-MM")
    ap.add_argument("--out", type=Path, default=DATA)
    a = ap.parse_args()
    months = [str(m) for m in pd.period_range(a.start, a.end, freq="M")]
    a.out.mkdir(parents=True, exist_ok=True)

    with ThreadPoolExecutor(6) as ex:
        bars = pd.concat(ex.map(lambda m: fetch(f"{BASE}/klines/BTCUSDT/1m/BTCUSDT-1m-{m}.zip").iloc[:, :5]
                                .set_axis(["time_ms", "open", "high", "low", "close"], axis=1), months))
        fund = pd.concat(ex.map(lambda m: fetch(f"{BASE}/fundingRate/BTCUSDT/BTCUSDT-fundingRate-{m}.zip").iloc[:, [0, 2]]
                                .set_axis(["time_ms", "rate"], axis=1), months))
    x = bars.to_numpy(float)
    if np.isnan(x).any() or fund.isna().any().any():
        raise SystemExit("The downloaded files contain gaps or an unknown layout; nothing was saved.")
    x = x[np.argsort(x[:, 0], kind="stable")]
    np.savez_compressed(a.out / "BTCUSDT_1m.npz", time_ms=x[:, 0].astype(np.int64), open=x[:, 1], high=x[:, 2],
                        low=x[:, 3], close=x[:, 4])
    fund.sort_values("time_ms").to_csv(a.out / "BTCUSDT_funding.csv", index=False)
    print(f"{len(x):,} one-minute bars and {len(fund):,} funding payments saved in {a.out}")


if __name__ == "__main__":
    main()
