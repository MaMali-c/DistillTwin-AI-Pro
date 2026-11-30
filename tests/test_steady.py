import json
import unittest
import numpy as np
from pydantic import ValidationError
from scipy.optimize import brentq
from distilltwin.steady import SolveRequest, solve, ConvergenceError
from distilltwin.column_thermo import ColumnProperties, benzene_pressure
from distilltwin.thermo import IdealRaoult, psat, DomainError
from distilltwin.data import BENZENE

class ColumnThermoTests(unittest.TestCase):
    def test_original_package_retains_domain(self):
        with self.assertRaises(DomainError): IdealRaoult().bubble_point(101.325,(.01,.99))
    def test_overlap_with_nist_antoine(self):
        for t in np.linspace(333.4,373.5,31):
            self.assertLess(abs(benzene_pressure(t)/psat(BENZENE,t)-1),.01)
    def test_normal_boiling_and_domain(self):
        self.assertAlmostEqual(brentq(lambda t:benzene_pressure(t)-101.325,350,355),353.22,delta=.2)
        with self.assertRaises(DomainError): benzene_pressure(600)
    def test_column_bubble_dew_full_envelope(self):
        p=ColumnProperties()
        for x in [.001,.01,.1,.5,.9,.99,.999]:
            eq=p.bubble_point(101.325,(x,1-x))
            dew=p.dew_point(101.325,eq.vapor)
            self.assertAlmostEqual(eq.temperature_K,dew.temperature_K,places=7)
    def test_caloric_extension_is_unchanged(self):
        for t in [350,375,384]:
            for phase in ['liquid','vapor']:
                self.assertEqual(ColumnProperties().enthalpy(t,(.3,.7),phase),IdealRaoult().enthalpy(t,(.3,.7),phase))

class MeshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=solve(SolveRequest())
    def test_overall_material_components_energy(self):
        r=self.r; p=r['products']; f=r['feed']; c=r['condenser']; b=r['kettle']
        D=p['distillate_kmol_h']; B=p['bottoms_kmol_h'];F=f['flow_kmol_h']
        self.assertLess(abs(F-D-B),1e-8)
        for z,xd,xb in [(f['benzene_fraction'],p['distillate_benzene'],b['x_benzene']),
                        (1-f['benzene_fraction'],1-p['distillate_benzene'],1-b['x_benzene'])]:
            self.assertLess(abs(F*z-D*xd-B*xb),1e-6)
        e=F*f['enthalpy_kJ_kmol']+3600*sum(r['duties'].values())-D*c['enthalpy_kJ_kmol']-B*b['liquid_enthalpy_kJ_kmol']
        self.assertLess(abs(e),.01)
    def test_independently_reconstructed_tray_mesh(self):
        r=self.r;s=r['stages']+[r['kettle']];p=ColumnProperties();c=r['condenser'];f=r['feed']
        for j,a in enumerate(s):
            x=a['liquid_composition'];y=a['vapor_composition'];t=a['temperature_K'];P=a['pressure_kPa']
            self.assertAlmostEqual(sum(x),1,places=12);self.assertAlmostEqual(sum(y),1,places=12)
            for xi,yi,pi in zip(x,y,p.vapor_pressures(t)):
                self.assertGreaterEqual(xi,0);self.assertLessEqual(xi,1)
                self.assertLess(abs(yi*P-xi*pi),1e-6)
            self.assertGreater(a['liquid_flow_kmol_h'],0);self.assertGreater(a['vapor_flow_kmol_h'],0)
            if j==20:continue
            lin=c['reflux_kmol_h'] if j==0 else s[j-1]['liquid_flow_kmol_h']
            xin=[c['benzene_fraction'],1-c['benzene_fraction']] if j==0 else s[j-1]['liquid_composition']
            hin=c['enthalpy_kJ_kmol'] if j==0 else s[j-1]['liquid_enthalpy_kJ_kmol']
            ff=f['flow_kmol_h'] if j+1==f['stage'] else 0
            for i in range(2):
                fi=[f['benzene_fraction'],1-f['benzene_fraction']][i]
                residual=lin*xin[i]+s[j+1]['vapor_flow_kmol_h']*s[j+1]['vapor_composition'][i]+ff*fi-a['liquid_flow_kmol_h']*x[i]-a['vapor_flow_kmol_h']*y[i]
                self.assertLess(abs(residual),1e-6)
            en=lin*hin+s[j+1]['vapor_flow_kmol_h']*s[j+1]['vapor_enthalpy_kJ_kmol']+ff*f['enthalpy_kJ_kmol']-a['liquid_flow_kmol_h']*a['liquid_enthalpy_kJ_kmol']-a['vapor_flow_kmol_h']*a['vapor_enthalpy_kJ_kmol']
            self.assertLess(abs(en),.01)
    def test_condenser_and_kettle(self):
        r=self.r;c=r['condenser'];top=r['stages'][0];bt=r['stages'][-1];b=r['kettle'];D=r['products']['distillate_kmol_h'];B=r['products']['bottoms_kmol_h']
        self.assertAlmostEqual(top['vapor_flow_kmol_h'],c['reflux_kmol_h']+D,places=6)
        self.assertAlmostEqual(bt['liquid_flow_kmol_h'],B+b['vapor_flow_kmol_h'],places=6)
        for i in range(2):
            self.assertLess(abs(bt['liquid_flow_kmol_h']*bt['liquid_composition'][i]-B*b['liquid_composition'][i]-b['vapor_flow_kmol_h']*b['vapor_composition'][i]),1e-6)
        qc=(D+c['reflux_kmol_h'])*c['enthalpy_kJ_kmol']-top['vapor_flow_kmol_h']*top['vapor_enthalpy_kJ_kmol']
        qr=B*b['liquid_enthalpy_kJ_kmol']+b['vapor_flow_kmol_h']*b['vapor_enthalpy_kJ_kmol']-bt['liquid_flow_kmol_h']*bt['liquid_enthalpy_kJ_kmol']
        self.assertAlmostEqual(qc/3600,r['duties']['condenser_kW'],places=7)
        self.assertAlmostEqual(qr/3600,r['duties']['reboiler_kW'],places=7)
    def test_physical_profile(self):
        t=[s['temperature_K'] for s in self.r['stages']]
        self.assertTrue(all(b>a for a,b in zip(t,t[1:])))
        self.assertGreater(self.r['products']['distillate_benzene'],.5)
        self.assertGreater(self.r['products']['bottoms_toluene'],.5)
        self.assertLess(self.r['diagnostics']['max_scaled_mesh_residual'],1e-8)
    def test_initialization_and_reproducibility(self):
        other=solve(SolveRequest(),initialization='flat')
        repeat=solve(SolveRequest())
        for r in [other,repeat]:
            np.testing.assert_allclose([s['temperature_K'] for s in r['stages']], [s['temperature_K'] for s in self.r['stages']],atol=1e-6,rtol=0)
            self.assertAlmostEqual(r['duties']['reboiler_kW'],self.r['duties']['reboiler_kW'],places=5)
    def test_specification_sensitivity(self):
        cases=[{'operating':{'reflux_ratio':1.5,'distillate_kmol_h':45}},
               {'column':{'feed_stage':12},'pressure':{'drop_per_stage_kPa':.03}},
               {'feed':{'condition':'subcooled-liquid','temperature_K':350}}]
        for case in cases:
            r=solve(SolveRequest.model_validate(case))
            self.assertLess(r['diagnostics']['max_scaled_mesh_residual'],1e-8)
    def test_invalid_inputs(self):
        for case in [{'feed':{'flow_kmol_h':-1}},{'feed':{'benzene_fraction':1.1}},
                     {'operating':{'distillate_kmol_h':100}}, {'operating':{'duty_kW':1000}},
                     {'pressure':{'top_kPa':149,'drop_per_stage_kPa':1}}, {'thermodynamic_model':'NRTL'},
                     {'feed':{'condition':'subcooled-liquid'}},{'column':{'feed_stage':0}}]:
            with self.assertRaises(ValidationError):SolveRequest.model_validate(case)
    def test_domain_and_thermal_rejections(self):
        for case in [{'pressure':{'top_kPa':150}}, {'feed':{'condition':'subcooled-liquid','temperature_K':380}}]:
            with self.assertRaises(DomainError):solve(SolveRequest.model_validate(case))
    def test_failure_never_returns_solution(self):
        with self.assertRaises(ConvergenceError):solve(SolveRequest(),max_nfev=1)

if __name__=='__main__':unittest.main()
