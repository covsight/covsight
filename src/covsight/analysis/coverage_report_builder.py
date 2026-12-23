'''
Created on Mar 27, 2020

@author: ballance
'''
from covsight.core.api import ScopeTypeT
from covsight.analysis.coverage_report import CoverageReport
from covsight.core.api import Coverpoint
from covsight.core.api import CoverTypeT
from collections import Counter
from math import ceil
from covsight.core.api import Cross


#: Scopes that can hold instances and covergroups, at any depth
_CONTAINERS = (
    ScopeTypeT.INSTANCE | ScopeTypeT.PROCESS | ScopeTypeT.BLOCK |
    ScopeTypeT.FUNCTION | ScopeTypeT.FORKJOIN | ScopeTypeT.GENERATE |
    ScopeTypeT.GENERIC | ScopeTypeT.CLASS | ScopeTypeT.PROGRAM |
    ScopeTypeT.PACKAGE | ScopeTypeT.TASK | ScopeTypeT.INTERFACE)


class CoverageReportBuilder(object):
    """
    Builds a coverage-report object from a UCIS database
    """
    
    def __init__(self, db):
        self.db = db
        self.report = CoverageReport()
        self._found = []  # (covergroup, instance path, depth)
    
    @staticmethod
    def build(db : 'UCIS') ->'CoverageReport':
        """
        Builds a CoverageReport object from a UCIS database
        """
        
        builder = CoverageReportBuilder(db)
        return builder._build()
        

    def _build(self)->'CoverageReport':

        all_coverage = 0.0
        all_div = 0
        for iscope in self.db.scopes(ScopeTypeT.INSTANCE):
            cov, div = self.build_covergroups(iscope)
            all_coverage += cov
            all_div += div
        self._name_covergroups()

        if all_div > 0:
            self.report.coverage = all_coverage / all_div
        else:
            self.report.coverage = 0.0

        return self.report

    def _name_covergroups(self):
        """Tell covergroups of the same name in different instances apart.

        A covergroup in a top-level instance goes by its own name, unless
        another top-level instance has one of that name. Every other one has
        its ``instance`` set, and an ``instname`` that starts with it.
        """
        top = Counter(cg.name for cg, _, depth in self._found if depth == 0)
        for cg, path, depth in self._found:
            if depth > 0 or top[cg.name] > 1:
                cg.instance = path
                cg.instname = path + "." + cg.name
            self.report.covergroup_m[cg.instname] = cg

    def build_covergroups(self, iscope, path=None, depth=0):
        """Add the covergroups of ``iscope`` and of every scope below it."""

        coverage = 0.0
        div = 0
        path = path or iscope.getScopeName()

        for cg_t in iscope.scopes(ScopeTypeT.COVERGROUP):
            cg = self.build_covergroup(cg_t, path)
            if cg.weight > 0:
                coverage += cg.coverage * cg.weight
            div += cg.weight
            self.report.covergroups.append(cg)
            self._found.append((cg, path, depth))

        for sub in iscope.scopes(_CONTAINERS):
            cov, d = self.build_covergroups(
                sub, path + "." + sub.getScopeName(), depth + 1)
            coverage += cov
            div += d

        return coverage, div

    def build_covergroup(self, cg_n, parent)->CoverageReport.Covergroup:
        path = parent + "." + cg_n.getScopeName()
        cg_r = CoverageReport.Covergroup(
            cg_n.getScopeName(),
            cg_n.getScopeName())
        
        cg_r.weight = cg_n.getWeight()
        
        for cp_in in cg_n.scopes(ScopeTypeT.COVERPOINT):
            cg_r.coverpoints.append(self.build_coverpoint(cp_in, path))
            
        for cr_in in cg_n.scopes(ScopeTypeT.CROSS):
            cg_r.crosses.append(self.build_cross(cr_in, path))

        for cg_in in cg_n.scopes(ScopeTypeT.COVERINSTANCE):
            cg_r.covergroups.append(self.build_covergroup(cg_in, path))
            
        # Determine the covergroup coverage.
        # If the covergroup has type-level coverpoints/crosses (the aggregate
        # view across all instances), use those. Otherwise fall back to the
        # average of sub-instances.
        coverage = 0.0
        div = 0

        if cg_r.coverpoints or cg_r.crosses:
            for cp in cg_r.coverpoints:
                if cp.weight > 0:
                    coverage += cp.coverage * cp.weight
                div += cp.weight

            for cr in cg_r.crosses:
                coverage += cr.coverage * cr.weight
                div += cr.weight
        else:
            for sub in cg_r.covergroups:
                if sub.weight > 0:
                    coverage += sub.coverage * sub.weight
                div += sub.weight

        if div > 0: coverage /= div

        cg_r.coverage = coverage
        
        return cg_r

    def build_coverpoint(self, cp_n : Coverpoint, parent):
        path = parent + "." + cp_n.getScopeName()
        cp_r = CoverageReport.Coverpoint(cp_n.getScopeName())
        cp_r.weight = cp_n.getWeight()
        
        # Read in bins — check both direct cover items and typed bin
        # sub-scopes (CVGBINSCOPE, IGNOREBINSCOPE, ILLEGALBINSCOPE).
        num_hit = 0
        total = 0

        def _collect_items(scope):
            """Yield (cover_item, effective_type) from a scope."""
            for ci in scope.coverItems(CoverTypeT.CVGBIN):
                yield ci, CoverTypeT.CVGBIN
            for ci in scope.coverItems(CoverTypeT.IGNOREBIN):
                yield ci, CoverTypeT.IGNOREBIN
            for ci in scope.coverItems(CoverTypeT.ILLEGALBIN):
                yield ci, CoverTypeT.ILLEGALBIN

        # Collect from direct items on the coverpoint
        sources = [cp_n]
        # Also collect from typed bin sub-scopes
        for sub in cp_n.scopes(ScopeTypeT.CVGBINSCOPE):
            sources.append(sub)
        for sub in cp_n.scopes(ScopeTypeT.IGNOREBINSCOPE):
            sources.append(sub)
        for sub in cp_n.scopes(ScopeTypeT.ILLEGALBINSCOPE):
            sources.append(sub)

        for src in sources:
            src_path = path if src is cp_n else path + "." + src.getScopeName()
            for ci_n, ct in _collect_items(src):
                cvg_data = ci_n.getCoverData()
                bin_obj = CoverageReport.CoverBin(
                    ci_n.getName(), cvg_data.at_least, cvg_data.data, ci_n)
                bin_obj.path = src_path + "." + ci_n.getName()
                if ct == CoverTypeT.CVGBIN:
                    cp_r.bins.append(bin_obj)
                    total += 1
                    if cvg_data.data >= cvg_data.at_least:
                        num_hit += 1
                elif ct == CoverTypeT.IGNOREBIN:
                    cp_r.ignore_bins.append(bin_obj)
                elif ct == CoverTypeT.ILLEGALBIN:
                    cp_r.illegal_bins.append(bin_obj)

        if total > 0:
            cp_r.coverage = (100*num_hit)/total
        else:
            cp_r.coverage = 0
        
        return cp_r
        

    def build_cross(self, cr_n : Cross, parent):
        path = parent + "." + cr_n.getScopeName()
        cr_r = CoverageReport.Cross(cr_n.getScopeName())
        cr_r.weight = cr_n.getWeight()
        cr_r.coverpoints = [
            cr_n.getIthCrossedCoverpoint(i).getScopeName()
            for i in range(cr_n.getNumCrossedCoverpoints())]
        
        # Read in bins
        num_hit = 0
        total = 0
        for ci_n in cr_n.coverItems(CoverTypeT.CVGBIN):
            cvg_data = ci_n.getCoverData()

            if cvg_data.data >= cvg_data.at_least:
                num_hit += 1
                
            cr_r.bins.append(CoverageReport.CoverBin(
                    ci_n.getName(),
                    cvg_data.at_least,
                    cvg_data.data,
                    ci_n))
            cr_r.bins[-1].path = path + "." + ci_n.getName()

            total += 1

        if total > 0: cr_r.coverage = (100*num_hit)/total
        
        return cr_r        
        
        
    
    
