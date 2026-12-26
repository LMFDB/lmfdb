// Certified L-function data from Euler factors, with the calculator of Platt and Costa.
//
// stdin:  degree conductor normalisation self_dual(-1,0,1) nmus mu_1 ... mu_nmus
//         then one line per prime p <= M:  p d re_0 im_0 re_1 im_1 ... re_d im_d
//         (coefficients of the Euler polynomial in the arithmetic normalisation, as decimal
//         strings; each gets a radius of 2^-ERR_EXP for the rounding of the input)
// stdout: one JSON object: rank, sign, leading term, zeros of L (and of its dual when
//         not self-dual), plot of Z(t), error flags.
//
// The zeros are certified (each to its own error bound). In degree >= 3 the calculator
// currently cannot confirm by Turing's method that no zero is missing, and reports
// ERR_RH_ERROR (2^34) in "errors": its own regression suite tolerates that for degree >= 3.
//
// Build, against a checkout of lfunctions built with ./configure && make lib:
//   g++ -std=c++17 -O2 -I$LFUN/include hmf_lfunc.cpp -o hmf_lfunc.exe -L$LFUN/build -llfun \
//       -lflint -lmpfr -lgmp -lprimesieve -Wl,-rpath,$LFUN/build
// (plus -I/-L/-rpath for FLINT, e.g. Sage's local/, and primesieve).
//
// Usage: hmf_lfunc.exe [max_t (default 30)] [plot points (default 512)]
//                      [target precision in bits (default DEFAULT_TARGET_PREC = 100)] < input
// The target precision is the precision to which the calculator isolates and certifies each
// zero (half-width 2^-(target+1)); the Hecke character L-functions use 40.
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>
#include <flint/arb.h>
#include <flint/acb.h>
#include <flint/acb_poly.h>
#include "glfunc.h"

static const slong INPREC = 400, ERR_EXP = 250, DIGITS = 30;
static std::map<uint64_t, std::vector<std::string>> factors;

static void callback(acb_poly_t poly, uint64_t p, int, int64_t, void *) {
  acb_poly_zero(poly);
  auto it = factors.find(p);
  if (it == factors.end()) return;   // zero poly: the calculator stops and flags ERR_INSUFF_EULER
  const auto &c = it->second;
  acb_t z; acb_init(z);
  for (size_t i = 0; 2 * i + 1 < c.size(); i++) {
    arb_set_str(acb_realref(z), c[2 * i].c_str(), INPREC);
    arb_set_str(acb_imagref(z), c[2 * i + 1].c_str(), INPREC);
    if (i > 0) { arb_add_error_2exp_si(acb_realref(z), -ERR_EXP); arb_add_error_2exp_si(acb_imagref(z), -ERR_EXP); }
    acb_poly_set_coeff_acb(poly, i, z);
  }
  acb_clear(z);
}

static std::string arbs(arb_srcptr x) {
  char *s = arb_get_str(x, DIGITS, ARB_STR_NO_RADIUS); std::string r(s); flint_free(s);
  return "\"" + r + "\"";
}
static double radius(arb_srcptr x) { return mag_get_d(arb_radref(x)); }

static void zeros_json(std::ostream &o, arb_srcptr z) {
  o << "[";
  for (int i = 0; !arb_is_zero(z + i); i++) o << (i ? "," : "") << arbs(z + i);
  o << "]";
}

int main(int argc, char **argv) {
  double max_t = argc > 1 ? atof(argv[1]) : 30.0;
  uint64_t npoints = argc > 2 ? strtoull(argv[2], 0, 10) : 512;
  int64_t target_prec = argc > 3 ? strtoll(argv[3], 0, 10) : DEFAULT_TARGET_PREC;
  uint64_t degree, conductor; double norm; int self_dual, nmus;
  std::string line;
  std::getline(std::cin, line);
  std::istringstream hs(line);
  hs >> degree >> conductor >> norm >> self_dual >> nmus;
  std::vector<double> mus(nmus);
  for (auto &m : mus) hs >> m;
  uint64_t last = 0;
  while (std::getline(std::cin, line)) {
    std::istringstream ls(line); uint64_t p; int d; ls >> p >> d;
    std::vector<std::string> c(2 * (d + 1));
    for (auto &x : c) ls >> x;
    factors[p] = c; last = p;
  }
  Lerror_t ecode = ERR_SUCCESS;
  Lparams_t P;
  P.degree = degree; P.conductor = conductor; P.normalisation = norm; P.mus = mus.data();
  P.target_prec = target_prec; P.wprec = 0; P.gprec = 0;
  P.self_dual = self_dual; P.rank = -1; P.cache_dir = (char *)".";
  Lfunc_t L = Lfunc_init_advanced(&P, &ecode);
  uint64_t M = Lfunc_nmax(L);
  if (last < M) {   // all primes <= M must be supplied (the input runs to the last prime <= M)
    std::cerr << "warning: Euler factors up to " << last << ", nmax " << M << std::endl;
  }
  ecode |= Lfunc_use_all_lpolys(L, callback, NULL);
  if (!fatal_error(ecode)) ecode |= Lfunc_compute(L);
  std::ostringstream o;
  o << "{\"nmax\":" << M << ",\"wprec\":" << Lfunc_wprec(L) << ",\"target_prec\":" << target_prec
    << ",\"errors\":" << ecode;
  if (fatal_error(ecode)) {
    o << ",\"fatal\":true}";
    std::cout << o.str() << std::endl;
    fprint_errors(stderr, ecode);
    return 1;
  }
  acb_srcptr s = Lfunc_sign(L);
  o << ",\"rank\":" << Lfunc_rank(L)
    << ",\"sign\":[" << arbs(acb_realref(s)) << "," << arbs(acb_imagref(s)) << "]"
    << ",\"sign_radius\":" << radius(acb_realref(s))
    << ",\"leading_term\":" << arbs(Lfunc_Taylor(L))
    << ",\"zeros\":"; zeros_json(o, Lfunc_zeros(L, 0));
  if (self_dual != 1) { o << ",\"dual_zeros\":"; zeros_json(o, Lfunc_zeros(L, 1)); }
  Lplot_t *pl = Lfunc_plot_data(L, 0, max_t, npoints);
  o << ",\"plot_delta\":" << pl->spacing << ",\"plot_values\":[";
  for (uint64_t k = 0; k < pl->n_points; k++) o << (k ? "," : "") << pl->points[k];
  o << "]}";
  Lfunc_clear_plot(pl);
  std::cout << o.str() << std::endl;
  fprint_errors(stderr, ecode);
  Lfunc_clear(L);
  return 0;
}
