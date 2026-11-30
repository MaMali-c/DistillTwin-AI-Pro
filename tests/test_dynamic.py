import unittest
import numpy as np
from copy import deepcopy
from distilltwin.steady import solve,SolveRequest
from distilltwin.dynamic import DynamicRequest,Trajectory,Disturbance,DynamicsError

class DynamicTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.steady=solve(SolveRequest())
 def trajectory(self,**kw):return Trajectory(DynamicRequest.model_validate(kw),self.steady)
 def test_initialization_and_300s_hold(self):
  q=self.trajectory(integration={'duration_s':300,'sample_interval_s':10})
  before=q.state.copy();records=q.run()
  np.testing.assert_allclose(q.state[:44],before[:44],atol=1e-9,rtol=0)
  self.assertLess(records[-1]['diagnostics']['energy_residual'],1e-9)
 def test_energy_reduction_directional_derivative(self):
  q=self.trajectory();m=q.model;c=m.base.copy();c['reboiler_kW']*=1.03
  e=m.evaluate(q.state,c);rate=m.rhs(0,q.state,c)
  step=1e-3
  plus=m.evaluate(q.state+step*rate,c);minus=m.evaluate(q.state-step*rate,c)
  du=(plus['m']*plus['u']-minus['m']*minus['u'])/(2*step)
  np.testing.assert_allclose(du,e['energy_rates']/3600,rtol=2e-5,atol=1e-5)
 def test_all_four_scenarios_conserve_and_respond(self):
  for variable,value in [('feed_benzene_fraction',.4),('feed_flow_kmol_h',110),('reflux_flow_kmol_h',110),('reboiler_kW',self.steady['duties']['reboiler_kW']*1.05)]:
   with self.subTest(variable=variable):
    q=self.trajectory(integration={'duration_s':60},disturbances=[dict(time_s=10,variable=variable,value=value)])
    initial=q.state.copy();records=q.run();e=q.model.evaluate(q.state,q.model.controls_at(q.time,q.events))
    self.assertGreater(np.max(abs(q.state[:44]-initial[:44])),1e-5)
    self.assertLess(records[-1]['diagnostics']['material_residual'],1e-7)
    self.assertLess(records[-1]['diagnostics']['energy_residual'],1e-6)
    self.assertTrue(np.all(e['m']>0));self.assertTrue(np.all(e['v'][1:]>0))
    self.assertLess(e['vle_residual'],1e-9)
    self.assertTrue(np.all((e['x']>0)&(e['x']<1)))
    np.testing.assert_allclose(e['x']+(1-e['x']),1,atol=0)
    # Independent whole-process accumulation rate from external streams.
    c=q.model.controls_at(q.time,q.events)
    self.assertAlmostEqual(sum(e['dm']),c['feed_flow_kmol_h']-c['distillate_kmol_h']-c['bottoms_kmol_h'],places=9)
    self.assertAlmostEqual(sum(e['dn']),c['feed_flow_kmol_h']*c['feed_benzene_fraction']-c['distillate_kmol_h']*e['x'][0]-c['bottoms_kmol_h']*e['x'][21],places=9)
 def test_exact_event_time_and_reproducibility(self):
  kw=dict(integration={'duration_s':20},disturbances=[dict(time_s=7.25,variable='feed_flow_kmol_h',value=110)])
  a=self.trajectory(**kw);b=self.trajectory(**kw);ra=a.run();b.run()
  self.assertIn(7.25,[r['time_s'] for r in ra]);np.testing.assert_array_equal(a.state,b.state)
 def test_integrator_tolerance_and_step_sensitivity(self):
  base=dict(disturbances=[dict(time_s=5,variable='feed_benzene_fraction',value=.4)])
  finals=[]
  for method,rtol,step in [('BDF',1e-7,2),('BDF',1e-8,.5),('Radau',1e-8,1)]:
   q=self.trajectory(**base,integration={'duration_s':20,'method':method,'rtol':rtol,'atol':1e-10,'max_step_s':step});q.run();finals.append(q.state)
  for v in finals[1:]:np.testing.assert_allclose(v[:44],finals[0][:44],atol=2e-6,rtol=0)
 def test_inventory_limits_and_invalid_states(self):
  q=self.trajectory();bad=q.state.copy();bad[0]=-1
  with self.assertRaises(DynamicsError):q.model.evaluate(bad,q.model.base)
  bad=q.state.copy();bad[22]=1.2
  with self.assertRaises(DynamicsError):q.model.evaluate(bad,q.model.base)
  c=q.model.base.copy();c['reboiler_kW']=100000
  with self.assertRaises(DynamicsError):q.model.evaluate(q.state,c)
  q=self.trajectory(assumptions={'minimum_inventory_fraction':.99},integration={'duration_s':60},disturbances=[dict(time_s=0,variable='distillate_kmol_h',value=100)])
  before=q.state.copy()
  with self.assertRaisesRegex(DynamicsError,'Inventory limit'):q.run()
  np.testing.assert_array_equal(q.state,before)
 def test_holdup_and_hydraulic_sensitivity(self):
  states=[]
  for factor in [.5,1,2]:
   q=self.trajectory(assumptions={'tray_holdup_kmol':.5*factor,'drum_holdup_kmol':5*factor,'kettle_holdup_kmol':5*factor,'hydraulic_time_s':10*factor},integration={'duration_s':20},disturbances=[dict(time_s=5,variable='feed_flow_kmol_h',value=110)])
   q.run();states.append(q.state.copy())
  self.assertGreater(np.max(abs(states[0]-states[2])),1e-4)
 def test_disturbance_validation(self):
  from pydantic import ValidationError
  for d in [dict(time_s=-1,variable='reboiler_kW',value=10),dict(time_s=1,variable='feed_benzene_fraction',value=1.1)]:
   with self.assertRaises(ValidationError):Disturbance.model_validate(d)
