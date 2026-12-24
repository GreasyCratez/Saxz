#include "../src/sx_tube.h"
#include <cstdio>
#include <cstdlib>
using namespace sx;
static double sr=44100;
static double pw(const std::vector<float>&x,int o,int N,double hz){double re=0,im=0,w=2*3.14159265358979*hz/sr;for(int i=0;i<N;i++){double q=2*3.14159265358979*i/N,v=x[o+i]*(0.35875-0.48829*cos(q)+0.14128*cos(2*q)-0.01168*cos(3*q));re+=v*cos(w*i);im-=v*sin(w*i);}return re*re+im*im;}
static double pitch(const std::vector<float>&x,int o,double f0){ // autocorrelation peak near period
  int N=16384; double best=-1e9; double P=sr/f0; int lo=int(P*.9)-1,hi=int(P*1.1)+2; std::vector<double> r(hi+2);
  for(int l=lo;l<=hi;l++){double s=0;for(int i=0;i<N;i++)s+=x[o+i]*x[o+i+l];r[l]=s;}
  int b=lo+1;for(int l=lo+1;l<hi;l++)if(r[l]>best){best=r[l];b=l;}
  double d=(r[b-1]-r[b+1])/(2*(r[b-1]-2*r[b]+r[b+1])); 
  // refine over 8 periods
  double T=b+d;for(int m: {2,4,8,16}){int c=int(T*m+.5);double q[5];for(int j=-2;j<=2;j++){double s=0;for(int i=0;i<N;i++)s+=x[o+i]*x[o+i+c+j];q[j+2]=s;}int k=1;for(int j=1;j<4;j++)if(q[j]>q[k])k=j;double e=(q[k-1]-q[k+1])/(2*(q[k-1]-2*q[k]+q[k+1]));T=(c+k-2+e)/m;}
  return sr/T;}
int main(int c,char**v){
  auto*t=new Tube; Rng r; 
  double cuts[]={.5,.333,.25,.18,.14,.09}; 
  for(int dbl=0;dbl<2;dbl++) for(double cut:cuts){ printf("%s cut %.2f\n",dbl?"DOUBLE":"SINGLE",cut);
    for(double g: {0.4,0.5,0.7,0.95}){ printf(" g%.2f ",g);
     for(int note: {36,48,60,72,84,91}){ double f=440*pow(2,(note-69)/12.); TubeSet s; s.period=sr/f; s.cut=cut; s.gamma=g; s.zeta=dbl?.3:.42; s.throat=dbl?6:0; double fr=dbl?3200:2300; s.reedW=2*sin(3.14159265358979*fr/sr); s.reedQ=dbl?.35:.6; s.lp=1-exp(-2*3.14159265358979*(dbl?5200:3800)/sr); s.loss=.96; s.mic=.6;
      t->clear(); t->jump(s); t->gam=0; t->tongue(s,.35); std::vector<float> x; float o[16];
      for(int k=0;k<44100*1.6;k+=16){t->run(s,o,16,r);for(float q:o)x.push_back(q);}
      double pk=0,at=0;for(int i=30000;i<50000;i++)pk=std::max(pk,(double)fabs(x[i])); double run=0;for(int i=0;i<30000;i++){run=std::max(run,(double)fabs(x[i])); } int on=0;for(int i=0;i<44100;i+=64){double m=0;for(int j=0;j<int(s.period)+64;j++)m=std::max(m,(double)fabs(x[i+j]));if(m>.7*pk){on=i;break;}}
      double p=pk>1e-3?pitch(x,30000,f):0; printf("|%5.2f %+5.0fc %3dms ",pk,p?1200*log2(p/f):-999,int(on/44.1));
      if(c>1&&note==60){printf("[");for(int h=1;h<9;h++)printf("%.0f ",10*log10(pw(x,30000,16384,p*h)/pw(x,30000,16384,p)+1e-9));printf("]");}
     } printf("\n");}}
}
