"""
Show Covergroups Command

Displays detailed information about covergroups including
hierarchical coverage data.
"""
from typing import Any, Dict, List
from covsight.analysis.coverage_report import CoverageReport
from covsight.cli.show_base import ShowBase


class ShowCovergroups(ShowBase):
    """
    Display detailed covergroup information.
    
    Shows:
    - List of all covergroups with coverage percentages
    - Coverpoints and crosses within each covergroup
    - Bin counts and coverage details
    """
    
    def get_data(self) -> Dict[str, Any]:
        """
        Extract covergroup information from the database.
        
        Returns:
            Dictionary containing covergroup details
        """
        from covsight.analysis.coverage_report_builder import CoverageReportBuilder
        
        # Build coverage report
        report = CoverageReportBuilder.build(self.db)
        
        # Collect covergroup data
        result = {
            "database": self.args.db,
            "covergroups": self._get_covergroups(report),
            "summary": {
                "total_covergroups": len(report.covergroups) if report.covergroups else 0,
                "overall_coverage": report.coverage,
            }
        }
        
        return result
    
    def _get_covergroups(self, report) -> List[Dict[str, Any]]:
        """Get detailed covergroup information."""
        covergroups = []
        
        if not report.covergroups:
            return covergroups
        
        for cg in report.covergroups:
            cg_data = {
                "name": cg.name,
                "coverage": cg.coverage,
                "weight": getattr(cg, 'weight', 1),
                "coverpoints": self._get_items(cg.coverpoints),
                "crosses": self._get_items(cg.crosses),
            }
            
            # Add statistics
            total_bins = 0
            covered_bins = 0
            for item in cg.items:
                total_bins += len(item.bins)
                covered_bins += sum(1 for b in item.bins if b.covered)
            
            cg_data["statistics"] = {
                "total_coverpoints": len(cg.coverpoints),
                "total_crosses": len(cg.crosses),
                "total_bins": total_bins,
                "covered_bins": covered_bins,
            }
            
            covergroups.append(cg_data)
        
        return covergroups
    
    def _get_items(self, items) -> List[Dict[str, Any]]:
        """Get details of a covergroup's coverpoints or crosses."""
        ret = []
        
        for cp in items:
            cp_data = {
                "name": cp.name,
                "coverage": cp.coverage,
            }
            
            if isinstance(cp, CoverageReport.Cross):
                cp_data["crossed"] = cp.coverpoints
            
            # Add bin information if requested
            if hasattr(self.args, 'include_bins') and self.args.include_bins:
                cp_data["bins"] = self._get_bins(cp)
            else:
                # Just counts
                if hasattr(cp, 'bins') and cp.bins:
                    cp_data["bin_count"] = len(cp.bins)
                    cp_data["covered_bin_count"] = sum(1 for b in cp.bins if b.covered)
            
            ret.append(cp_data)
        
        return ret
    
    def _get_bins(self, cp) -> List[Dict[str, Any]]:
        """Get bin details for a coverpoint."""
        bins = []
        
        if not hasattr(cp, 'bins') or not cp.bins:
            return bins
        
        for bin in cp.bins:
            bins.append({
                "name": bin.name,
                "count": bin.count,
                "at_least": getattr(bin, 'at_least', 1),
            })
        
        return bins
