"""Finite-horizon performance metrics; units explicit, never infer a settled state."""
import numpy as np
from .control import CV

def metrics(records,logs,config):
    if len(records)<2 or len(logs)<2:return {'available':False}
    logs=[r for r in logs if r['time_s']>=records[0]['time_s']]
    if len(logs)<2:return {'available':False}
    records=[r for r in records if r['time_s']>=logs[0]['time_s']]
    if len(records)<2:return {'available':False}
    t=np.array([r['time_s'] for r in logs]);y=np.array([r['actual'] for r in logs]);sp=np.array([r['setpoints'] for r in logs]);u=np.array([r['actuators'] for r in logs]);e=sp-y
    event_time=float(t[0])
    for a,b in zip(records,records[1:]):
        if any(a['feed'][k]!=b['feed'][k] for k in ('flow_kmol_h','benzene_fraction','temperature_K')):event_time=b['time_s']
    changed=np.flatnonzero(np.any(abs(np.diff(sp,axis=0))>1e-12,axis=1))
    if len(changed):event_time=max(event_time,t[changed[-1]+1])
    out={};band=np.array([.05,.05,.0005,.0005])
    for j,name in enumerate(CV):
        within=abs(e[:,j])<=band[j];last_bad=np.flatnonzero(~within)
        idx=max(int(np.searchsorted(t,event_time)),0 if not len(last_bad) else last_bad[-1]+1)
        settled=idx<len(t) and t[-1]-t[idx]>=30 and np.all(sp[idx:,j]==sp[-1,j])
        changes=np.flatnonzero(abs(np.diff(sp[:,j]))>1e-12)
        rise=None;overshoot=None
        if len(changes)==1:
            k=changes[0]+1;delta=sp[k,j]-sp[k-1,j];response=(y[k:,j]-sp[k-1,j])/delta
            a=np.flatnonzero(response>=.1);b=np.flatnonzero(response>=.9)
            if len(a) and len(b):rise=float(t[k+b[0]]-t[k+a[0]])
            overshoot=float(max(0.,max(response)-1)*100)
        out[name]=dict(IAE=float(np.trapezoid(abs(e[:,j]),t)),ISE=float(np.trapezoid(e[:,j]**2,t)),ITAE=float(np.trapezoid((t-t[0])*abs(e[:,j]),t)),settling_time_s=float(t[idx]-event_time) if settled else None,rise_time_s=rise,overshoot_percent=overshoot,terminal_error=float(e[-1,j]),steady_state_error=None,settling_band=float(band[j]),error_unit='kmol' if j<2 else 'mol/mol')
    tt=np.array([r['time_s'] for r in records]);qr=np.array([r['duties']['reboiler_kW'] for r in records]);qc=np.array([r['duties']['condenser_kW'] for r in records])
    energy=np.array(records[-1].get('control_energy_kWh',[float(np.sum(qr[:-1]*np.diff(tt))/3600),float(np.trapezoid(abs(qc),tt)/3600)]))-np.array(records[0].get('control_energy_kWh',[0.,0.]))
    violation=np.any((y<np.array(config.mpc.output_min))|(y>np.array(config.mpc.output_max)),axis=1)
    return dict(available=True,outputs=out,total_actuator_movement=np.sum(abs(np.diff(u,axis=0)),axis=0).tolist(),output_violation_duration_s=float(np.sum(np.diff(t)*violation[:-1])),actuator_saturation_duration_s=float(np.sum(np.diff(t)*np.array([r['saturated'] for r in logs[:-1]]))),reboiler_energy_kWh=float(energy[0]),condenser_energy_magnitude_kWh=float(energy[1]),fallback_samples=sum(r['status'].startswith('MPC fallback') for r in logs),definitions='Trapezoidal sampled errors; integrated physical RHS duties over retained history (kWh). Violation durations left-held between samples. Settling measured after last detected disturbance/setpoint event; requires 30 s remaining within fixed absolute band; finite-horizon only. ITAE time since retained start. MV movement units D/B/L kmol/h and QR kW.')
