import io,json,unittest
from copy import deepcopy
from unittest.mock import patch
from zipfile import ZipFile
from xml.etree import ElementTree
import numpy as np
from fastapi.testclient import TestClient
from distilltwin.api import app
from distilltwin.steady import solve,SolveRequest
from distilltwin.dynamic import DynamicRequest,Disturbance
from distilltwin.sessions import Session,SessionManager,SessionError
from distilltwin.dynamic_api import manager

class SessionTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.steady=solve(SolveRequest())
 def request(self):return DynamicRequest(integration={'duration_s':20},disturbances=[{'time_s':7,'variable':'feed_flow_kmol_h','value':110}])
 def test_pause_resume_reset_and_speed_independence(self):
  a=Session(self.request(),self.steady);b=Session(self.request(),self.steady)
  a.command('start',launch=False);b.command('start',launch=False)
  a.step();state=a.trajectory.state.copy();a.command('pause',launch=False);a.step()
  np.testing.assert_array_equal(state,a.trajectory.state)
  a.command('resume',launch=False);a.request.integration.speed=100
  while a.status=='running':a.step()
  while b.status=='running':b.step()
  np.testing.assert_array_equal(a.trajectory.state,b.trajectory.state)
  self.assertEqual(a.status,'completed');a.command('reset',launch=False)
  self.assertEqual(a.status,'idle');self.assertEqual(a.trajectory.time,0)
  np.testing.assert_array_equal(a.trajectory.state,a.trajectory.model.initial)
 def test_disturbance_history_and_failed_session(self):
  s=Session(self.request(),self.steady);s.command('start',launch=False);s.step()
  with self.assertRaises(SessionError):s.add(Disturbance(time_s=1,variable='feed_flow_kmol_h',value=90))
  s.add(Disturbance(time_s=10,variable='feed_temperature_K',value=384))
  while s.status=='running':s.step()
  self.assertEqual(s.status,'failed');self.assertFalse(s.response()['validated']);self.assertIn('subcooled',s.error)
  self.assertLess(s.trajectory.time,10)
 def test_memory_bound_and_session_isolation(self):
  a=Session(self.request(),self.steady);b=Session(self.request(),self.steady)
  a.add(Disturbance(time_s=0,variable='reflux_flow_kmol_h',value=90))
  self.assertEqual(b.trajectory.model.base['reflux_flow_kmol_h'],100)
  self.assertNotEqual(a.id,b.id)
  for _ in range(1100):a.records.append(deepcopy(a.records[0]))
  self.assertEqual(len(a.records),1000)
  m=SessionManager(capacity=1)
  with patch('distilltwin.dynamic.solve',return_value=self.steady):m.create(self.request())
  with self.assertRaises(SessionError):m.create(self.request())
  m.close()
 def test_api_control_history_export_errors(self):
  manager.close();client=TestClient(app)
  with patch('distilltwin.dynamic.solve',return_value=self.steady):
   r=client.post('/api/dynamic/initialize',json=self.request().model_dump())
  self.assertEqual(r.status_code,200,r.text);sid=r.json()['session_id'];prefix='/api/dynamic/sessions/'+sid
  self.assertEqual(client.post(prefix+'/resume').status_code,409)
  self.assertEqual(client.get(prefix+'/history').json()['points'][0]['time_s'],0)
  self.assertEqual(client.get(prefix+'/frames/0').status_code,200)
  self.assertEqual(client.get(prefix+'/frames/1').status_code,404)
  self.assertEqual(client.post(prefix+'/speed',json={'value':20}).status_code,200)
  self.assertEqual(client.post(prefix+'/speed',json={'value':0}).status_code,422)
  for fmt in ['csv','xlsx','json']:
   result=client.get(prefix+'/export/'+fmt);self.assertEqual(result.status_code,200)
   if fmt=='xlsx':
    with ZipFile(io.BytesIO(result.content)) as z:
     for name in z.namelist():ElementTree.fromstring(z.read(name))
   if fmt=='csv':self.assertIn('T_20_K',result.text)
  self.assertEqual(client.post(prefix+'/stop').status_code,200)
  self.assertEqual(client.post(prefix+'/reset').status_code,200)
  self.assertEqual(client.delete(prefix).status_code,200)
  self.assertEqual(client.get(prefix+'/state').status_code,404)
  self.assertEqual(client.post('/api/dynamic/initialize',json={'assumptions':{'tray_holdup_kmol':-1}}).status_code,422)
  manager.close()
