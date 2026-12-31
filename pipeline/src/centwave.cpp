// centwave.cpp — stage 2b: CWT peak picking over ROIs (port of xcms centWave)
// Faithful: EIC(sum), estimateChromNoise(trim), continuousPtsAboveThreshold(Idx),
// getLocalNoiseEstimate, mexh CWT (1/sqrt(scale), 1024-pt mother on [-8,8]).
// Best-effort pending对拍 calibration: localMax window sizing, ridge gap.
#include <cmath>
#include <algorithm>
#include <vector>
#include "centwave.hpp"

namespace cw {

static double trimmed_mean(std::vector<double> x, double trim) {
    std::sort(x.begin(), x.end());
    size_t n = x.size();
    size_t lo = (size_t)std::floor((double)n * trim);
    size_t hi = n - lo;
    if (hi <= lo) return x.empty() ? 0 : x[x.size() / 2];
    double s = 0;
    for (size_t i = lo; i < hi; i++) s += x[i];
    return s / (double)(hi - lo);
}

static double estimateChromNoise(const std::vector<double> &x, double trim, int minPts) {
    std::vector<double> gz;
    for (double v : x) if (v > 0) gz.push_back(v);
    if ((int)gz.size() < minPts) {
        if (x.empty()) return 0;
        double s = 0; for (double v : x) s += v;
        return s / x.size();
    }
    return trimmed_mean(gz, trim);
}

static bool continuousPtsAboveThreshold(const std::vector<double> &y, double thr, int num) {
    int run = 0;
    for (double v : y) {
        if (v >= thr) { if (++run >= num) return true; }
        else run = 0;
    }
    return false;
}

static void continuousPtsAboveThresholdIdx(std::vector<char> &flag, const std::vector<double> &y, double thr, int num) {
    flag.assign(y.size(), 0);
    int run = 0;
    std::vector<int> start(y.size(), 0);
    for (size_t i = 0; i < y.size(); i++) {
        if (y[i] >= thr) {
            start[i] = run == 0 ? (int)i : start[i - 1];
            run++;
            if (run >= num)
                for (size_t k = start[i]; k <= i; k++) flag[k] = 1;
        } else run = 0;
    }
}

static double sd_of(const std::vector<double> &v) {
    if (v.size() < 2) return 1;
    double m = 0; for (double x : v) m += x;
    m /= v.size();
    double s = 0; for (double x : v) s += (x - m) * (x - m);
    return std::sqrt(s / (v.size() - 1));
}

static void localNoiseEstimate(const std::vector<double> &d, const std::vector<int> &td,
                               const std::vector<int> &ftd, int noiserange_lo, int Nscantime,
                               double thr, int num, double &baseline, double &sdnoise) {
    if ((int)d.size() < Nscantime) {
        std::vector<double> n1;
        for (size_t i = 0; i < td.size(); i++)
            if (!std::binary_search(ftd.begin(), ftd.end(), td[i])) n1.push_back(d[i]);
        std::vector<char> cp;
        continuousPtsAboveThresholdIdx(cp, n1, thr, num);
        std::vector<double> n1f;
        for (size_t i = 0; i < n1.size(); i++) if (!cp[i]) n1f.push_back(n1[i]);
        double b1 = 1, s1 = 1;
        if (n1f.size() > 1) {
            double m = 0; for (double v : n1f) m += v;
            b1 = m / n1f.size(); s1 = sd_of(n1f);
        }
        int d1 = -1, d2 = -1;
        for (size_t i = 0; i < td.size(); i++) {
            if (d1 < 0 && td[i] == ftd.front()) d1 = (int)i;
            if (td[i] == ftd.back()) d2 = (int)i;
        }
        std::vector<double> n2;
        if (d1 >= 0)
            for (int i = std::max(0, d1 - noiserange_lo); i < d1 && i < (int)d.size(); i++) n2.push_back(d[i]);
        if (d2 >= 0)
            for (int i = d2; i <= std::min((int)d.size() - 1, d2 + noiserange_lo); i++) n2.push_back(d[i]);
        std::vector<char> cp2;
        continuousPtsAboveThresholdIdx(cp2, n2, thr, num);
        std::vector<double> n2f;
        for (size_t i = 0; i < n2.size(); i++) if (!cp2[i]) n2f.push_back(n2[i]);
        double b2 = 1, s2 = 1;
        if (n2f.size() > 1) {
            double m = 0; for (double v : n2f) m += v;
            b2 = m / n2f.size(); s2 = sd_of(n2f);
        }
        baseline = std::min(b1, b2);
        sdnoise = std::min(s1, s2);
    } else {
        std::vector<double> t(d);
        std::sort(t.begin(), t.end());
        size_t lo = (size_t)(t.size() * 0.05), hi = (size_t)(t.size() * 0.95);
        if (hi <= lo) { baseline = sdnoise = 1; return; }
        std::vector<double> mid(t.begin() + lo, t.begin() + hi);
        double m = 0; for (double v : mid) m += v;
        baseline = m / mid.size();
        sdnoise = sd_of(mid);
    }
}

static const int MOTHER_N = 1024;
static const double XLIM = 8.0;

static void cwt_mexh(const double *d, int n, const std::vector<int> &scales,
                     std::vector<double> &wCoefs) {
    static double psi[MOTHER_N];
    static bool init = false;
    if (!init) {
        for (int i = 0; i < MOTHER_N; i++) {
            double x = -XLIM + 16.0 * i / (MOTHER_N - 1);
            psi[i] = 2.0 / std::sqrt(3.0) * std::pow(M_PI, -0.25) * (1 - x * x) * std::exp(-x * x / 2);
        }
        init = true;
    }
    int ns = (int)scales.size();
    wCoefs.assign((size_t)n * ns, 0.0);
    for (int si = 0; si < ns; si++) {
        int sc = scales[si];
        std::vector<double> w;
        for (int i = 0; i < MOTHER_N; i += sc) w.push_back(psi[i]);
        int lw = (int)w.size();
        int half = lw / 2;
        double norm = 1.0 / std::sqrt((double)sc);
        for (int i = 0; i < n; i++) {
            double acc = 0;
            int jlo = std::max(0, i - half), jhi = std::min(n - 1, i + (lw - 1 - half));
            for (int j = jlo; j <= jhi; j++)
                acc += d[j] * w[j - (i - half)];
            wCoefs[(size_t)i * ns + si] = norm * acc;
        }
    }
}

static void localMaxColumn(const double *col, int n, int winSize, std::vector<char> &out) {
    out.assign(n, 0);
    std::vector<int> mx;
    for (int i = 0; i < n; i++) {
        bool isMax = true;
        int lo = std::max(0, i - winSize / 2), hi = std::min(n - 1, i + winSize / 2);
        for (int j = lo; j <= hi; j++) {
            if (j == i) continue;
            if (col[j] > col[i] || (col[j] == col[i] && j < i)) { isMax = false; break; }
        }
        if (isMax && col[i] > 0) { out[i] = 1; mx.push_back(i); }
    }
    for (size_t k = 0; k + 1 < mx.size(); k++) {
        if (mx[k + 1] - mx[k] < winSize) {
            if (col[mx[k]] <= col[mx[k + 1]]) out[mx[k]] = 0;
            else out[mx[k + 1]] = 0;
        }
    }
}

struct Ridge { std::vector<int> idx; };

static void getRidges(const std::vector<char> &localMax, int n, int ns, int gap,
                      std::vector<Ridge> &ridges) {
    for (int i = 0; i < n; i++) {
        if (localMax[(size_t)i * ns + 0]) {
            Ridge r; r.idx.assign(ns, -1); r.idx[0] = i;
            ridges.push_back(r);
        }
    }
    for (int s = 1; s < ns; s++) {
        std::vector<char> taken(n, 0);
        for (auto &r : ridges) {
            int last = -1;
            for (int k = s - 1; k >= 0; k--)
                if (r.idx[k] >= 0) { last = r.idx[k]; break; }
            if (last < 0) continue;
            int best = -1, bd = gap + 1;
            for (int j = std::max(0, last - gap); j <= std::min(n - 1, last + gap); j++)
                if (localMax[(size_t)j * ns + s] && !taken[j]) {
                    int dd = std::abs(j - last);
                    if (dd < bd) { bd = dd; best = j; }
                }
            if (best >= 0) { r.idx[s] = best; taken[best] = 1; }
        }
        for (int j = 0; j < n; j++)
            if (localMax[(size_t)j * ns + s] && !taken[j]) {
                Ridge r; r.idx.assign(ns, -1); r.idx[s] = j;
                ridges.push_back(r);
            }
    }
}

// stage 2b driver: over ROIs, returns number of candidate peaks
int run_cwt_stage(const double *mz, const double *inten, const int *scanidx, int nmz,
                  int nscans, const RoiInfo *rois, int nroi, const CwtParams &p,
                  std::vector<PeakOut> &peaks) {
    // scales from peakwidth and scan spacing (deltat from median scan dt)
    std::vector<int> scales;
    double dt = p.deltat > 0 ? p.deltat : 0.2;
    int lo = std::max(1, (int)std::ceil(dt * p.peakwidth_min));
    int hi = std::max(lo, (int)std::ceil(dt * p.peakwidth_max));
    for (int s = lo; s <= hi; s += 2) scales.push_back(s);
    if (scales.empty()) scales.push_back(lo);
    int ns = (int)scales.size();
    int minPW = scales[0];
    int noiserange_lo = minPW * 3, noiserange_hi = scales.back() * 3;

    peaks.clear();
    std::vector<double> d;
    std::vector<int> td, ftd;
    std::vector<double> wCoefs;
    std::vector<char> localMax;
    std::vector<Ridge> ridges;

    for (int f = 0; f < nroi; f++) {
        int scmin = rois[f].scmin, scmax = rois[f].scmax;
        int N = scmax - scmin + 1;
        if (N < 2) continue;
        int sr1 = std::max(1, scmin - noiserange_hi);
        int sr2 = std::min(nscans, scmax + noiserange_hi);
        // EIC over [sr1,sr2]
        d.assign(sr2 - sr1 + 1, 0.0);
        td.clear();
        for (int s = sr1; s <= sr2; s++) td.push_back(s);
        for (int s = sr1; s <= sr2; s++) {
            int b = scanidx[s - 1];
            int e = (s < nscans) ? scanidx[s] : nmz;
            double acc = 0;
            for (int j = b; j < e; j++)
                if (mz[j] >= rois[f].mzmin && mz[j] <= rois[f].mzmax) acc += inten[j];
            d[s - sr1] = acc;
        }
        ftd.clear();
        int scTol = noiserange_lo;  // scRangeTol
        for (int s = std::max(sr1, scmin - scTol); s <= std::min(sr2, scmax + scTol); s++)
            ftd.push_back(s);
        std::sort(ftd.begin(), ftd.end());
        double noise = estimateChromNoise(d, 0.05, 3 * minPW);
        std::vector<double> fd;
        for (int s : ftd) fd.push_back(d[s - sr1]);
        if (p.firstBaselineCheck && !continuousPtsAboveThreshold(fd, noise, p.prefilter_min))
            continue;
        double baseline, sdnoise;
        localNoiseEstimate(d, td, ftd, noiserange_lo, nscans, noise, p.prefilter_min, baseline, sdnoise);
        baseline = std::max(1.0, std::min(baseline, noise));
        sdnoise = std::max(1.0, sdnoise);
        double sdthr = sdnoise * p.snthresh;
        bool any = false;
        for (double v : fd) if (v - baseline >= sdthr) { any = true; break; }
        if (!any) continue;
        int n = (int)d.size();
        cwt_mexh(d.data(), n, scales, wCoefs);
        // localMax per scale (window grows with scale; MSW: winSize = max(5, scale-ish))
        localMax.assign((size_t)n * ns, 0);
        std::vector<char> col;
        for (int si = 0; si < ns; si++) {
            int win = std::max(5, scales[si]);
            std::vector<double> c(n);
            for (int i = 0; i < n; i++) c[i] = wCoefs[(size_t)i * ns + si];
            localMaxColumn(c.data(), n, win, col);
            for (int i = 0; i < n; i++) localMax[(size_t)i * ns + si] = col[i];
        }
        ridges.clear();
        getRidges(localMax, n, ns, 3, ridges);
        // candidate check: any scale in ridge with coef >= baseline + sdthr
        for (auto &r : ridges) {
            bool hit = false;
            int besti = -1;
            double bestv = -1e18;
            for (int si = 0; si < ns; si++) {
                if (r.idx[si] < 0) continue;
                double v = wCoefs[(size_t)r.idx[si] * ns + si];
                if (v - baseline >= sdthr) hit = true;
                if (v > bestv) { bestv = v; besti = r.idx[si]; }
            }
            if (!hit || besti < 0) continue;
            // peak position: prefer index at smallest alive scale
            int pos = r.idx[0] >= 0 ? r.idx[0] : besti;
            if (pos < 0 || pos >= n) continue;
            // must be within original ROI scans
            int scanAt = td[pos];
            bool inside = std::binary_search(ftd.begin(), ftd.end(), scanAt);
            if (!inside) continue;
            PeakOut pk;
            pk.mz = rois[f].mz;
            pk.rt_scan = scanAt;
            pk.maxo = d[pos];
            pk.sn = (d[pos] - baseline) / sdnoise;
            pk.roi = f;
            peaks.push_back(pk);
        }
    }
    return (int)peaks.size();
}

}  // namespace cw
