"""Analytic gates and simple hand-calculable statistical checks."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from compare import plan,exact_sign,holm,effect,sensitivities
base=np.ones((16,3))
assert not plan(base,base,base)['quantitative_gate']
x=base*2
x[:4,0]=1
assert plan(x,base,base)['quantitative_gate']
x[4,1]=1.0005
assert plan(x,base,base)['wins']==44 and not plan(x,base,base)['quantitative_gate']
x=base*1.01;x[0,1]=.05
assert plan(x,base,base)['joint_wins']==47 and not plan(x,base,base)['quantitative_gate']
assert exact_sign(4,4)==0.125 and exact_sign(2,4)==1 and exact_sign(0,0)==1
np.testing.assert_allclose(holm([.04,.008,.015]),[.04,.024,.03])
e=effect(2*base,base,list(range(16)),draws=50)
np.testing.assert_allclose(e[['low','high','ratio']],2.0)
assert np.all(e.wins==16)
assert np.all(e.p_holm==6/65536)
print('PASS strict comparison, rounding, three means, exact sign, step-down and paired constant')
