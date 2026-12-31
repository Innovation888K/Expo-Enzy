#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>
#include <map>
#include <mutex>
#include <numeric>
#include <set>
#include <sstream>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#include <omp.h>

#include "mzxml_parser.h"
#include "centwave.hpp"
#include "file_util.h"

namespace fs = std::filesystem;

static double g_ms1_ppm = 25.0;
static double g_rt_bw = 5.0;
static double g_min_fraction = 0.2;
static double g_noise = 500.0;
static double g_sn = 5.0;
static double g_pw_min = 5.0;
static double g_pw_max = 30.0;
static int g_threads = 4;

struct Peak {
    double mz = 0.0;
    double rt = 0.0;
    double maxo = 0.0;
};

struct Sample {
    std::string name;
    std::vector<double> rt;
    std::vector<Peak> peaks;
};

struct RawPoint {
    double mz;
    double inten;
    int scan;
};

struct Feature {
    double mz = 0.0;
    double rt = 0.0;
    std::vector<double> values;
};

static double median(std::vector<double> x) {
    if (x.empty()) return 0.0;
    size_t n = x.size() / 2;
    std::nth_element(x.begin(), x.begin() + n, x.end());
    double m = x[n];
    if (x.size() % 2 == 0) {
        double lo = *std::max_element(x.begin(), x.begin() + n);
        m = 0.5 * (lo + m);
    }
    return m;
}

static double mz_tol(double mz) {
    return std::max(0.005, mz * g_ms1_ppm * 1e-6);
}

static std::string sanitize(std::string s) {
    for (char &c : s) {
        if (c == ',' || c == '"' || c == '\n' || c == '\r') c = '_';
    }
    return s;
}

static Sample load_sample(const fs::path &path) {
    Sample s;
    s.name = sanitize(path.stem().string());
    auto scans = MzXMLParser::parse(path.string());
    std::vector<Scan> ms1;
    ms1.reserve(scans.size());
    for (auto &sc : scans) {
        if (sc.ms_level == 1 && !sc.peaks.empty()) ms1.push_back(std::move(sc));
    }
    std::sort(ms1.begin(), ms1.end(), [](const Scan &a, const Scan &b) {
        return a.retention_time < b.retention_time;
    });
    if (ms1.empty()) return s;

    s.rt.reserve(ms1.size());
    std::vector<double> fmz, finten;
    std::vector<int> scanidx;
    std::vector<RawPoint> points;
    size_t total = 0;
    for (auto &sc : ms1) total += sc.peaks.size();
    fmz.reserve(total);
    finten.reserve(total);
    points.reserve(total);
    for (size_t i = 0; i < ms1.size(); ++i) {
        s.rt.push_back(ms1[i].retention_time);
        scanidx.push_back((int)fmz.size());
        auto pk = ms1[i].peaks;
        std::sort(pk.begin(), pk.end(), [](const auto &a, const auto &b) {
            return a.first < b.first;
        });
        for (auto &p : pk) {
            if (p.first <= 0.0 || p.second < std::max(1000.0, g_noise * 2.0)) continue;
            fmz.push_back(p.first);
            finten.push_back(p.second);
            points.push_back({p.first, p.second, (int)i});
        }
    }
    if (points.empty()) return s;
    std::sort(points.begin(), points.end(), [](const RawPoint &a, const RawPoint &b) {
        if (a.mz != b.mz) return a.mz < b.mz;
        return a.scan < b.scan;
    });

    std::vector<cw::RoiInfo> rois;
    size_t i = 0;
    while (i < points.size()) {
        size_t j = i + 1;
        double tol = mz_tol(points[i].mz);
        while (j < points.size() && points[j].mz - points[i].mz <= tol) ++j;
        std::vector<RawPoint> slice(points.begin() + i, points.begin() + j);
        std::sort(slice.begin(), slice.end(), [](const RawPoint &a, const RawPoint &b) {
            return a.scan < b.scan;
        });
        size_t k = 0;
        while (k < slice.size()) {
            size_t q = k + 1;
            while (q < slice.size() && slice[q].scan - slice[q-1].scan <= 1) ++q;
            if (q - k >= 5) {
                std::vector<double> mzs;
                double mzmin = 1e100, mzmax = 0.0, maxint = 0.0;
                int scmin = 1e9, scmax = -1;
                mzs.reserve(q - k);
                for (size_t z = k; z < q; ++z) {
                    mzs.push_back(slice[z].mz);
                    mzmin = std::min(mzmin, slice[z].mz);
                    mzmax = std::max(mzmax, slice[z].mz);
                    maxint = std::max(maxint, slice[z].inten);
                    scmin = std::min(scmin, slice[z].scan);
                    scmax = std::max(scmax, slice[z].scan);
                }
                if (scmax - scmin + 1 >= 5 && maxint >= g_noise * 10.0) {
                    rois.push_back({median(mzs), mzmin, mzmax, scmin, scmax});
                }
            }
            k = q;
        }
        i = j;
    }
    if (rois.empty()) return s;

    std::vector<double> spacing;
    for (size_t k = 1; k < s.rt.size(); ++k) {
        if (s.rt[k] > s.rt[k-1]) spacing.push_back(s.rt[k] - s.rt[k-1]);
    }
    cw::CwtParams cp;
    if (!spacing.empty()) cp.deltat = median(spacing);
    cp.ppm = g_ms1_ppm;
    cp.peakwidth_min = g_pw_min;
    cp.peakwidth_max = g_pw_max;
    cp.snthresh = g_sn;
    cp.prefilter_min = 3;
    cp.prefilter_int = (int)g_noise;
    std::vector<cw::PeakOut> outs;
    cw::run_cwt_stage(fmz.data(), finten.data(), scanidx.data(), (int)fmz.size(),
                      (int)ms1.size(), rois.data(), (int)rois.size(), cp, outs);
    for (auto &o : outs) {
        if (o.maxo < g_noise * 20.0 || o.sn < std::max(20.0, g_sn * 4.0)) continue;
        int sc = (int)o.rt_scan;
        if (sc < 0 || sc >= (int)s.rt.size()) continue;
        s.peaks.push_back({o.mz, s.rt[sc], o.maxo});
    }
    std::sort(s.peaks.begin(), s.peaks.end(), [](const Peak &a, const Peak &b) {
        if (a.mz != b.mz) return a.mz < b.mz;
        return a.rt < b.rt;
    });
    return s;
}

static void align_to_center(Sample &sample, const Sample &center) {
    if (sample.peaks.empty() || center.peaks.empty()) return;
    std::vector<double> cmz;
    cmz.reserve(center.peaks.size());
    for (auto &p : center.peaks) cmz.push_back(p.mz);

    std::map<int, std::vector<double>> bins;
    for (auto &p : sample.peaks) {
        double tol = mz_tol(p.mz);
        auto it = std::lower_bound(cmz.begin(), cmz.end(), p.mz - tol);
        double best = 1e100;
        double delta = 0.0;
        for (; it != cmz.end() && *it <= p.mz + tol; ++it) {
            size_t k = it - cmz.begin();
            double dt = std::abs(center.peaks[k].rt - p.rt);
            if (dt < 15.0 && dt < best) {
                best = dt;
                delta = center.peaks[k].rt - p.rt;
            }
        }
        if (best < 1e99) bins[(int)(p.rt / 60.0)].push_back(delta);
    }
    if (bins.empty()) return;
    std::vector<double> bx, by;
    for (auto &kv : bins) {
        if (kv.second.size() >= 3) {
            bx.push_back((kv.first + 0.5) * 60.0);
            by.push_back(median(kv.second));
        }
    }
    if (bx.empty()) return;
    for (auto &p : sample.peaks) {
        double d;
        if (p.rt <= bx.front()) d = by.front();
        else if (p.rt >= bx.back()) d = by.back();
        else {
            auto it = std::upper_bound(bx.begin(), bx.end(), p.rt);
            size_t k = it - bx.begin();
            double t = (p.rt - bx[k-1]) / (bx[k] - bx[k-1]);
            d = by[k-1] + t * (by[k] - by[k-1]);
        }
        p.rt += d;
    }
}

struct IndexedPeak {
    double mz;
    double rt;
    double inten;
    int sample;
};

static std::vector<Feature> group_features(const std::vector<Sample> &samples) {
    std::vector<IndexedPeak> all;
    size_t total = 0;
    for (auto &s : samples) total += s.peaks.size();
    all.reserve(total);
    for (size_t i = 0; i < samples.size(); ++i) {
        for (auto &p : samples[i].peaks) all.push_back({p.mz, p.rt, p.maxo, (int)i});
    }
    std::sort(all.begin(), all.end(), [](const IndexedPeak &a, const IndexedPeak &b) {
        if (a.mz != b.mz) return a.mz < b.mz;
        return a.rt < b.rt;
    });

    std::vector<Feature> features;
    size_t min_samples = std::max<size_t>(1, (size_t)std::ceil(samples.size() * g_min_fraction));
    size_t i = 0;
    while (i < all.size()) {
        double tol = mz_tol(all[i].mz);
        size_t j = i + 1;
        while (j < all.size() && all[j].mz - all[i].mz <= tol) ++j;
        std::vector<size_t> idx(j - i);
        std::iota(idx.begin(), idx.end(), i);
        std::sort(idx.begin(), idx.end(), [&](size_t a, size_t b) {
            return all[a].rt < all[b].rt;
        });
        std::vector<char> used(idx.size(), 0);
        while (true) {
            int best = -1;
            int best_density = -1;
            for (size_t a = 0; a < idx.size(); ++a) {
                if (used[a]) continue;
                int density = 0;
                for (size_t b = 0; b < idx.size(); ++b) {
                    if (!used[b] && std::abs(all[idx[a]].rt - all[idx[b]].rt) <= g_rt_bw) ++density;
                }
                if (density > best_density) { best_density = density; best = (int)a; }
            }
            if (best < 0) break;
            double center_rt = all[idx[best]].rt;
            std::vector<int> chosen;
            std::vector<int> chosen_sample(samples.size(), -1);
            for (size_t b = 0; b < idx.size(); ++b) {
                if (used[b] || std::abs(all[idx[b]].rt - center_rt) > g_rt_bw) continue;
                int sp = all[idx[b]].sample;
                if (chosen_sample[sp] < 0) {
                    chosen_sample[sp] = (int)b;
                    chosen.push_back((int)b);
                } else {
                    int old = chosen_sample[sp];
                    double dnew = std::abs(all[idx[b]].rt - center_rt);
                    double dold = std::abs(all[idx[old]].rt - center_rt);
                    if (dnew < dold) chosen_sample[sp] = (int)b;
                }
            }
            if ((int)chosen.size() >= (int)min_samples) {
                Feature f;
                f.values.assign(samples.size(), 0.0);
                std::vector<double> mzs, rts;
                for (size_t sp = 0; sp < chosen_sample.size(); ++sp) {
                    int b = chosen_sample[sp];
                    if (b < 0) continue;
                    used[b] = 1;
                    const auto &p = all[idx[b]];
                    f.values[sp] = p.inten;
                    mzs.push_back(p.mz);
                    rts.push_back(p.rt);
                }
                f.mz = median(mzs);
                f.rt = median(rts);
                features.push_back(std::move(f));
            } else {
                for (int b : chosen) used[b] = 1;
            }
        }
        i = j;
    }
    std::sort(features.begin(), features.end(), [](const Feature &a, const Feature &b) {
        if (a.mz != b.mz) return a.mz < b.mz;
        return a.rt < b.rt;
    });
    return features;
}

int main(int argc, char **argv) {
    if (argc < 3) {
        std::cerr << "usage: " << argv[0] << " <block_dir> <polarity> [outdir] "
                     "[--ms1-ppm 25] [--ms2-ppm 15] [--sn 5] [--noise 500] "
                     "[--peak-width-min 5] [--peak-width-max 30] [--rt-bw 5] "
                     "[--min-fraction 0.2] [--threads 4]\n";
        return 1;
    }
    fs::path dir = argv[1];
    std::string polarity = argv[2];
    fs::path outdir = argc > 3 ? fs::path(argv[3]) : fs::path("/app/out");
    for (int i = 4; i + 1 < argc; i += 2) {
        std::string key = argv[i];
        double val = std::stod(argv[i + 1]);
        if (key == "--ms1-ppm") g_ms1_ppm = val;
        else if (key == "--ms2-ppm") std::cerr << "note: ms2-ppm is reserved; current MetTD path is MS1-only\n";
        else if (key == "--sn") g_sn = val;
        else if (key == "--noise") g_noise = val;
        else if (key == "--peak-width-min") g_pw_min = val;
        else if (key == "--peak-width-max") g_pw_max = val;
        else if (key == "--rt-bw") g_rt_bw = val;
        else if (key == "--min-fraction") g_min_fraction = val;
        else if (key == "--threads") g_threads = (int)val;
        else std::cerr << "unknown option ignored: " << key << "\n";
    }
    if (!fs::is_directory(dir)) {
        std::cerr << "not a directory: " << dir << "\n";
        return 2;
    }
    fs::create_directories(outdir);
    std::vector<fs::path> files;
    for (auto &p : fs::recursive_directory_iterator(dir)) {
        if (!p.is_regular_file()) continue;
        std::string ext = p.path().extension().string();
        std::transform(ext.begin(), ext.end(), ext.begin(), ::tolower);
        if (ext == ".mzml" || ext == ".mzxml") files.push_back(p.path());
    }
    std::sort(files.begin(), files.end());
    if (files.size() < 2) {
        std::cerr << "need at least two mzML/mzXML files\n";
        return 3;
    }

    omp_set_num_threads(std::max(1, g_threads));
    std::cerr << "params ms1_ppm=" << g_ms1_ppm << " sn=" << g_sn << " noise=" << g_noise
              << " peakwidth=" << g_pw_min << "-" << g_pw_max << " rt_bw=" << g_rt_bw
              << " min_fraction=" << g_min_fraction << " threads=" << g_threads << "\n";
    std::vector<Sample> samples(files.size());
    std::atomic<size_t> done(0);
    #pragma omp parallel for schedule(dynamic)
    for (long i = 0; i < (long)files.size(); ++i) {
        samples[i] = load_sample(files[i]);
        size_t d = ++done;
        std::cerr << "[" << d << "/" << files.size() << "] " << samples[i].name
                  << " scans=" << samples[i].rt.size() << " peaks=" << samples[i].peaks.size() << "\n";
    }

    size_t center = 0;
    for (size_t i = 1; i < samples.size(); ++i) {
        if (samples[i].peaks.size() > samples[center].peaks.size()) center = i;
    }
    for (size_t i = 0; i < samples.size(); ++i) {
        if (i != center) align_to_center(samples[i], samples[center]);
    }
    auto features = group_features(samples);
    std::cerr << "features=" << features.size() << " polarity=" << polarity << "\n";

    std::string base = dir.filename().string();
    for (char &c : base) if (!std::isalnum((unsigned char)c) && c != '_' && c != '-') c = '_';
    fs::path out = outdir / (base + "_peaktable.csv");
    std::ofstream ofs;
    if (!fileutil::open_write(ofs, out.string())) {
        std::cerr << "cannot write " << out << "\n";
        return 4;
    }
    ofs << "variable_id,mz,rt";
    for (auto &s : samples) ofs << "," << s.name;
    ofs << "\n";
    char buf[256];
    for (size_t i = 0; i < features.size(); ++i) {
        std::snprintf(buf, sizeof(buf), "F%06zu,%.6f,%.3f", i + 1, features[i].mz, features[i].rt);
        ofs << buf;
        for (double v : features[i].values) {
            std::snprintf(buf, sizeof(buf), ",%.6f", v);
            ofs << buf;
        }
        ofs << "\n";
    }
    std::cerr << "wrote " << out << "\n";
    return 0;
}
