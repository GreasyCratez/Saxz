#define main main2
#include "bench.cpp"
#undef main
int main(int,char**){
  auto*t=new Tube; Rng r; double cuts[]={.5,.333,.25,.18,.14,.10,.08};
  for(int dbl=0;dbl<2;dbl++)for(double cut:cuts)for(double loss:{.90,.96})for(double fk:{1500.,3500.}){ printf("%s cut %.2f loss %.2f fc %.0f+3f0\n        ",dbl?"DBL":"SGL",cut,loss,fk);
   double gs[]={.36,.4,.45,.5,.6,.7,.85,1.0}; for(double g:gs)printf(" g%-5.2f",g); printf("\n");
   for(double z:{.15,.25,.4,.6,.9,1.3}){ printf("  z%.2f ",z); for(double g:gs){ char m[8]; int k=0;
     for(int note:{38,50,58,66,74,81}){ double f=440*pow(2,(note-69)/12.); TubeSet s; s.period=sr/f; s.cut=cut; s.gamma=g; s.zeta=z; s.throat=dbl?6:0; double fr=dbl?3200:2300; s.reedW=2*sin(3.14159265*fr/sr); s.reedQ=dbl?.5:.8; s.lp=1-exp(-2*3.14159265*std::min(15000.,fk+3*f)/sr); s.loss=loss; s.mic=0;
      t->clear(); t->jump(s); t->gam=0; t->tongue(s,.35); std::vector<float> x; float o[16];
      for(int q=0;q<30000;q+=16){t->run(s,o,16,r);for(float e:o)x.push_back(e);}
      double fx=f*pow(2,-.0/12), h1=0; for(double c:{-60.,-40.,-25.,-12.,0.})h1=std::max(h1,pw(x,20000,8192,f*pow(2,c/1200))); double tot=0; for(int i=20000;i<28192;i++)tot+=x[i]*x[i]; tot/=8192; double a1=2*sqrt(h1)/(8192*.35875);
      double share=.5*a1*a1/(tot+1e-12); double sub=sqrt(pw(x,20000,8192,fx*.5))*2/(8192*.35875);
      m[k++]= tot<1e-5?'.':share<.12?'o':sub>.3*a1?'s':share<.25?'x':'#'; }
     m[k]=0; printf(" %s",m);} printf("\n");}
  }}
