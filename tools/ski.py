"""Ski area snow from the Weather Prediction Center's 48-hour snowfall percentiles, written to ski.json for ski.html.
Every 48-hour period in WPC's newest hourly cycle is kept. The mountains are listed in ski-settings.json.
The download, reading and checking steps come from the ski_snow.py project."""
import base64, json, math, re, tempfile, time, urllib.request, zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np

BASE_URL = "https://ftp-wpc.ncep.noaa.gov/prob_precip_portal/co/"
GRID = dict(lon0=-74.0, lat0=40.8, dx=.0275, dy=.02, nx=262, ny=341)      # New England, about 2.2 km


def get(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": "sne-model-center"})
    for k in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception:
            if k == 3:
                raise
            time.sleep(3 * (k + 1))


def listing(url):
    html = get(url).decode("utf-8", "replace")
    return [h for h in re.findall(r'href="([^"?#]+)"', html) if not h.startswith("/")]


def read_messages(path, forced_pct=None, units=None):
    # the official NWS amount has no percentile; it is kept under the key "nws"
    """Every 48-hour percentile field in a GRIB2 file, in inches."""
    import eccodes as ec
    out = []

    def key(h, k, cast=ec.codes_get):
        try:
            return cast(h, k)
        except ec.CodesInternalError:
            return None

    with open(path, "rb") as f:
        while (h := ec.codes_grib_new_from_file(f)) is not None:
            try:
                d, t = key(h, "validityDate"), key(h, "validityTime")
                end = datetime.strptime(f"{d:08d}{t:04d}", "%Y%m%d%H%M").replace(tzinfo=timezone.utc)
                length = key(h, "lengthOfTimeRange")
                hours = {1: 1, 10: 3, 11: 6, 12: 12, 2: 24}.get(
                    key(h, "indicatorOfUnitForTimeRange", ec.codes_get_long), None)
                hours = length * hours if length is not None and hours else None
                if hours != 48:
                    continue
                pct = forced_pct if forced_pct is not None else key(h, "percentileValue")
                if pct is None:
                    pct = "nws"
                ref = datetime.strptime(
                    f"{key(h, 'dataDate'):08d}{key(h, 'dataTime'):04d}", "%Y%m%d%H%M"
                ).replace(tzinfo=timezone.utc)
                ec.codes_set(h, "missingValue", 1e20)
                v = ec.codes_get_array(h, "values").astype(float)
                v[(v > 1e19) | (v < 0)] = np.nan       # WPC also uses an undeclared -9999
                cat, num = key(h, "parameterCategory"), key(h, "parameterNumber")
                # 0-1-11 snow depth and 0-1-29 total snowfall are in metres
                u = units or ("m" if (cat, num) in ((1, 11), (1, 29)) else None)
                if u is None:
                    raise RuntimeError(f"{path}: parameter 0-{cat}-{num} is not a snowfall depth I know. "
                             "The file may have changed.")
                v *= {"m": 39.3701, "mm": 0.0393701, "in": 1.0}[u]
                lat = ec.codes_get_array(h, "latitudes")
                lon = (ec.codes_get_array(h, "longitudes") + 180) % 360 - 180
                nx = key(h, "Nx") or key(h, "Ni")
                ny = key(h, "Ny") or key(h, "Nj")
                shp = (ny, nx)
                out.append(dict(pct=pct, end=end, start=end - timedelta(hours=48), ref=ref,
                                v=v.reshape(shp), lat=lat.reshape(shp), lon=lon.reshape(shp),
                                src=Path(path).name))
            finally:
                ec.codes_release(h)
    return out


def ordered(s):
    """WPC calls these 'exceedance percentiles', where 10% exceedance is the HIGH
    end. Work out which way round the files are from the data itself."""
    lo, mid, hi = s[10], s[50], s[90]
    if not (lo["v"].shape == mid["v"].shape == hi["v"].shape):
        raise RuntimeError("The three percentile grids have different sizes.")
    if np.nanmean(lo["v"]) > np.nanmean(hi["v"]):
        print("NOTE: files are labelled by exceedance (10% = high end); swapped 10 and 90.")
        lo, hi = hi, lo
    ok = np.isfinite(lo["v"] + mid["v"] + hi["v"])
    bad = np.mean(((lo["v"] > mid["v"] + 0.15) | (mid["v"] > hi["v"] + 0.15))[ok])
    if bad > 0.01:
        raise RuntimeError(f"Percentiles are out of order at {bad:.0%} of points. These are not a matching set.")
    if np.nanmax(hi["v"]) > 150:
        raise RuntimeError(f"Largest value is {np.nanmax(hi['v']):.0f} inches: units look wrong.")
    return lo, mid, hi


def crop(m, box=(40.2, 48.2, -75, -65.5)):
    a, b, c, d = box
    keep = (m["lat"] > a) & (m["lat"] < b) & (m["lon"] > c) & (m["lon"] < d)
    if not keep.any():
        raise RuntimeError(f"{m['src']}: the grid does not cover New England.")
    r, q = np.where(keep.any(1))[0], np.where(keep.any(0))[0]
    s = np.s_[r[0]:r[-1] + 1, q[0]:q[-1] + 1]
    return {**m, "v": m["v"][s], "lat": m["lat"][s], "lon": m["lon"][s]}


def fill_edges(v, passes=4):
    """Extend shading a few cells past the coast so it meets the drawn shoreline."""
    v = v.copy()
    for _ in range(passes):
        p = np.pad(v, 1, constant_values=np.nan)
        n = np.stack([p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]])
        c = np.isfinite(n).sum(0)
        m = np.where(c > 0, np.nansum(n, 0) / np.maximum(c, 1), np.nan)
        v = np.where(np.isfinite(v), v, m)
    return v


def download(base, outdir):
    """Newest 48-hour cycle that holds the three snow percentiles for the same periods, plus the official amount."""
    cycles = sorted((d for d in listing(base) if re.fullmatch(r"ppp_co_48hr_\d{10}/", d)), reverse=True)
    for d in cycles:
        names = listing(base + d)
        want = {p: {n[-10:]: n for n in names if re.match(rf"ndfd_co_pw48ip0p{p}_", n)} for p in (10, 50, 90)}
        if not want[10] or not set(want[10]) == set(want[50]) == set(want[90]):
            continue                      # still being uploaded: use the hour before
        paths = []
        for n in [x for w in want.values() for x in w.values()] + [n for n in names if n.startswith("ndfd_co_w48i_")]:
            q = Path(outdir) / n
            q.write_bytes(get(base + d + n))
            paths.append(q)
        return paths
    raise RuntimeError(f"No complete 48-hour snow percentile set under {base}")


def periods(msgs, now):
    """[complete 10/50/90 sets], earliest period first, none that has already ended"""
    sets = {}
    for m in msgs:
        if m["pct"] in (10, 50, 90, "nws"):
            sets.setdefault(m["start"], {})[m["pct"]] = m
    out = [s for k, s in sorted(sets.items()) if {10, 50, 90} <= set(s) and s[50]["end"] > now and now - s[50]["ref"] < timedelta(hours=14)]
    if not out:
        raise RuntimeError("No current 48-hour period in these files.")
    return out


def sample(places, lo, mid, hi, nws):
    """low, most likely, high and official amount at the nearest 2.5 km grid point"""
    rows = {}
    for name, (st, la, lo_) in places.items():
        d2 = (mid["lat"] - la) ** 2 + ((mid["lon"] - lo_) * math.cos(math.radians(la))) ** 2
        ij = np.unravel_index(np.argmin(d2), d2.shape)
        vals = [float(m["v"][ij]) for m in (lo, mid, hi)]
        if math.sqrt(d2[ij]) * 111.2 > 6 or not np.all(np.isfinite(vals)):
            print("  no WPC value at", name)
            continue
        o = float(nws["v"][ij]) if nws else math.nan
        rows[name] = [round(x, 3) for x in vals] + [round(o, 3) if math.isfinite(o) else None]
    return rows


def shading(mid):
    """the most likely amount on the plain grid the page draws from"""
    from scipy.interpolate import LinearNDInterpolator
    v = fill_edges(mid["v"], 8)
    ok = np.isfinite(v)
    X, Y = np.meshgrid(GRID["lon0"] + np.arange(GRID["nx"]) * GRID["dx"], GRID["lat0"] + np.arange(GRID["ny"]) * GRID["dy"])
    f = LinearNDInterpolator(np.c_[mid["lon"][ok], mid["lat"][ok]], v[ok])(X, Y)
    return (np.nan_to_num(f) * 50).round().clip(0, 65000).astype("<u2")       # fiftieths of an inch


def write(path, sets, places, now, sample_data=False):
    out, buf = [], []
    for s in sets:
        # New England only: Western mountains can really top 150 inches
        lo, mid, hi = ordered({p: crop(s[p]) for p in (10, 50, 90)})
        rows = sample(places, lo, mid, hi, crop(s["nws"]) if "nws" in s else None)
        if not rows:
            raise RuntimeError("no mountains found")
        z = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")
        out.append(dict(start=z(mid["start"]), end=z(mid["end"]), issued=z(mid["ref"]), rows=rows))
        buf.append(shading(mid).ravel())
    b = np.concatenate(buf).view("u1").reshape(-1, 2).T.tobytes()
    d = dict(updated=now.strftime("%Y-%m-%dT%H:%M:%SZ"), grid=GRID, periods=out, deflate=base64.b64encode(zlib.compress(b, 9)).decode())
    if sample_data:
        d["sample"] = True
    Path(path).write_text(json.dumps(d, separators=(",", ":")))
    print("ski areas", len(out[0]["rows"]), "mountains,", len(out), "periods, issued", out[0]["issued"], flush=True)


def main(path="ski.json", settings="ski-settings.json", now=None):
    now = now or datetime.now(timezone.utc)
    places = json.loads(Path(settings).read_text())["places"]
    with tempfile.TemporaryDirectory() as d:
        msgs = [m for f in download(BASE_URL, d) for m in read_messages(f)]
    write(path, periods(msgs, now), places, now)


if __name__ == "__main__":
    main()
