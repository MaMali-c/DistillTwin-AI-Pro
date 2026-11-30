import math
import unittest
from distilltwin.data import BENZENE, TOLUENE, COMPONENTS
from distilltwin.thermo import (IdealRaoult, DomainError, psat, composition,
    latent_heat, pure_enthalpy, pure_cp, cp_vapor)

class ThermodynamicsTests(unittest.TestCase):
    def setUp(self):
        self.p = IdealRaoult()

    def test_normal_boiling_pressure_benzene(self):
        self.assertLess(abs(psat(BENZENE,353.3)/101.325-1), .002)

    def test_normal_boiling_pressure_toluene(self):
        self.assertLess(abs(psat(TOLUENE,383.8)/101.325-1), .002)

    def test_independent_antoine_overlap(self):
        # Alternate Willingham 1945 correlation, not the implemented Eon fit.
        for t in (334., 340., 350., 354.):
            alternate = 100*10**(4.01814-1203.835/(t-53.226))
            self.assertLess(abs(psat(BENZENE,t)/alternate-1), .01)

    def test_latent_reference_benzene(self):
        # Same compilation as fit: consistency check, not independent validation.
        self.assertLess(abs(latent_heat(BENZENE,353.3)/30720-1), .005)

    def test_latent_reference_toluene(self):
        self.assertLess(abs(latent_heat(TOLUENE,383.8)/33180-1), .005)

    def test_latent_independent_benzene(self):
        for t, h in ((313.,33000.),(328.,32200.),(343.,31400.),(353.,30900.)):
            self.assertLess(abs(latent_heat(BENZENE,t)/h-1), .02)

    def test_latent_independent_toluene(self):
        for t, h in ((380.,33500.),(403.,32100.)):
            self.assertLess(abs(latent_heat(TOLUENE,t)/h-1), .02)

    def test_liquid_cp_reference(self):
        for c, expected in ((BENZENE,135.69),(TOLUENE,157.026)):
            self.assertLess(abs(pure_cp(c,298.15,"liquid")/expected-1), .02)

    def test_vapor_cp_independent_reference(self):
        for c,t,expected in ((BENZENE,333.15,93.32),(BENZENE,368.15,103.98),
                             (TOLUENE,371.2,130.08),(TOLUENE,396.2,138.87)):
            self.assertLess(abs(cp_vapor(c,t)/expected-1), .02)

    def test_pure_bubble_dew(self):
        for z,t in (((1.,0.),353.3),((0.,1.),383.8)):
            b=self.p.bubble_point(101.325,z)
            d=self.p.dew_point(101.325,z)
            self.assertAlmostEqual(b.temperature_K,d.temperature_K,places=8)
            self.assertLess(abs(b.temperature_K-t), .1)

    def test_bubble_equations_and_roundtrip_grid(self):
        for t in (334.,345.,360.,373.):
            for xb in (.01,.2,.5,.8,.99):
                x=(xb,1-xb)
                p=sum(zi*psat(c,t) for zi,c in zip(x,COMPONENTS))
                if p>150: continue
                b=self.p.bubble_point(p,x)
                self.assertLess(abs(b.temperature_K-t),1e-8)
                self.assertLess(abs(sum(b.vapor)-1),1e-10)
                self.assertGreater(b.vapor[0],x[0])
                d=self.p.dew_point(p,b.vapor)
                self.assertLess(abs(d.temperature_K-t),1e-8)
                for a,v in zip(x,d.liquid):
                    self.assertLess(abs(a-v),1e-9)

    def test_dew_above_bubble(self):
        b=self.p.bubble_point(101.325,(.5,.5))
        d=self.p.dew_point(101.325,(.5,.5))
        self.assertLess(b.temperature_K,d.temperature_K)

    def test_pressure_sensitivity(self):
        ts=[self.p.bubble_point(p,(.5,.5)).temperature_K for p in (90,100,110)]
        self.assertEqual(ts,sorted(ts))

    def test_tolerance_sensitivity(self):
        values=[self.p.bubble_point(101.325,(.5,.5),tol).temperature_K
                for tol in (1e-5,1e-8,1e-12)]
        self.assertLess(max(values)-min(values),1e-7)

    def test_reproducibility(self):
        self.assertEqual(self.p.bubble_point(101.325,(.5,.5)),
                         self.p.bubble_point(101.325,(.5,.5)))

    def test_reference_state(self):
        for c in COMPONENTS:
            self.assertEqual(pure_enthalpy(c,298.15,"liquid"),0.)

    def test_enthalpy_latent_identity(self):
        for c in COMPONENTS:
            for t in (298.15,320.,360.,400.):
                self.assertAlmostEqual(pure_enthalpy(c,t,"vapor")-
                    pure_enthalpy(c,t,"liquid"),latent_heat(c,t),places=9)

    def test_enthalpy_cp_derivative(self):
        for phase in ("liquid","vapor"):
            for c in COMPONENTS:
                for t in (299.,320.,380.):
                    dt=1e-3
                    derivative=(pure_enthalpy(c,t+dt,phase)-pure_enthalpy(c,t-dt,phase))/(2*dt)
                    self.assertAlmostEqual(derivative,pure_cp(c,t,phase),places=5)

    def test_enthalpy_continuity_at_cp_knot(self):
        for c in COMPONENTS:
            for phase in ("liquid","vapor"):
                delta=abs(pure_enthalpy(c,300+1e-8,phase)-pure_enthalpy(c,300-1e-8,phase))
                self.assertLess(delta,1e-5)

    def test_mixture_energy_extensivity(self):
        # Ideal mixing at equal T: stream energy is additive.
        for phase in ("liquid","vapor"):
            h=self.p.enthalpy(360,(.3,.7),phase)
            expected=.3*pure_enthalpy(BENZENE,360,phase)+.7*pure_enthalpy(TOLUENE,360,phase)
            self.assertAlmostEqual(h,expected,places=10)

    def test_positive_heat_capacity(self):
        for c in COMPONENTS:
            for t in range(299,401):
                for phase in ("liquid","vapor"):
                    self.assertGreater(pure_cp(c,t,phase),0)

    def test_vapor_pressure_monotonic(self):
        for c in COMPONENTS:
            lo,hi=c.vapor_pressure_range
            values=[psat(c,lo+(hi-lo)*i/10) for i in range(11)]
            self.assertEqual(values,sorted(values))

    def test_invalid_compositions(self):
        for z in ((-.1,1.1),(.5,.4),(1,0,0),(math.nan,0),(math.inf,0),(True,0),None):
            with self.subTest(z=z), self.assertRaises(DomainError):
                self.p.bubble_point(101.325,z)

    def test_invalid_pressure(self):
        for p in (-1,0,151,math.nan,math.inf,True):
            with self.subTest(p=p), self.assertRaises(DomainError):
                self.p.bubble_point(p,(.5,.5))

    def test_invalid_temperature(self):
        for t in (200,401,math.nan,math.inf,True):
            with self.subTest(t=t), self.assertRaises(DomainError):
                self.p.enthalpy(t,(.5,.5),"liquid")

    def test_vapor_pressure_extrapolation_rejected(self):
        with self.assertRaises(DomainError): psat(BENZENE,380.)

    def test_column_bottom_domain_blocker(self):
        with self.assertRaises(DomainError):
            self.p.bubble_point(101.325,(.01,.99))

    def test_unbracketed_root(self):
        with self.assertRaises(DomainError):
            self.p.bubble_point(1,(.5,.5))

    def test_invalid_phase(self):
        with self.assertRaises(DomainError):
            self.p.enthalpy(350,(.5,.5),"solid")

    def test_invalid_tolerance(self):
        for tol in (0,-1,1,math.nan):
            with self.assertRaises(DomainError):
                self.p.bubble_point(101.325,(.5,.5),tol)

if __name__ == "__main__":
    unittest.main()

