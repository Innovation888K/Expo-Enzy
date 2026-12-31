#pragma once
#include <vector>

namespace cw {

struct RoiInfo {
    double mz, mzmin, mzmax;
    int scmin, scmax;
};

struct CwtParams {
    double ppm = 25.0;
    double peakwidth_min = 5, peakwidth_max = 30;
    double snthresh = 5;
    int prefilter_min = 3;
    int prefilter_int = 500;
    double deltat = -1;  // median scan spacing (sec); -1 = auto
    bool firstBaselineCheck = true;
};

struct PeakOut {
    double mz, rt_scan, maxo, sn;
    int roi;
};

int run_cwt_stage(const double *mz, const double *inten, const int *scanidx, int nmz,
                  int nscans, const RoiInfo *rois, int nroi, const CwtParams &p,
                  std::vector<PeakOut> &peaks);

}  // namespace cw
