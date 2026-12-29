// 3x3x3 convolutions of a picture decoder on a processor with a matrix unit (AMX, bf16).
// Pictures come and go as float32 [T][H][W][C]; inside, channels are grouped by 32 so that 16 neighbours along a line are one tile.
#define _GNU_SOURCE
#include <immintrin.h>
#include <omp.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <unistd.h>
typedef uint16_t u16;
#define ALIGNED __attribute__((aligned(64)))
#define INLINE static inline __attribute__((always_inline))
int amx_init(void){return (int)syscall(SYS_arch_prctl,0x1023,18);}
static void tiles_on(void){static const uint8_t cfg[64] ALIGNED={1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0, 64,0,64,0,64,0,64,0,64,0,64,0,64,0,64,0, 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0, 16,16,16,16,16,16,16,16,0,0,0,0,0,0,0,0};_tile_loadconfig(cfg);}
INLINE void transpose16(__m512i*r){__m512i t[16];
 for(int i=0;i<16;i+=2){t[i]=_mm512_unpacklo_epi32(r[i],r[i+1]);t[i+1]=_mm512_unpackhi_epi32(r[i],r[i+1]);}
 for(int i=0;i<16;i+=4){r[i]=_mm512_unpacklo_epi64(t[i],t[i+2]);r[i+1]=_mm512_unpackhi_epi64(t[i],t[i+2]);r[i+2]=_mm512_unpacklo_epi64(t[i+1],t[i+3]);r[i+3]=_mm512_unpackhi_epi64(t[i+1],t[i+3]);}
 for(int i=0;i<16;i+=8)for(int j=0;j<4;j++){t[i+j]=_mm512_shuffle_i32x4(r[i+j],r[i+j+4],0x88);t[i+j+4]=_mm512_shuffle_i32x4(r[i+j],r[i+j+4],0xdd);}
 for(int j=0;j<8;j++){r[j]=_mm512_shuffle_i32x4(t[j],t[j+8],0x88);r[j+8]=_mm512_shuffle_i32x4(t[j],t[j+8],0xdd);}}
// weights bf16 [O][C][3][3][3] -> panels of 32 outputs: [O/32][27][C/32][2 tiles]
void pack_conv(const u16*w,long O,long C,u16*dst){long op=(O+31)/32,cb=C/32;
#pragma omp parallel for schedule(dynamic,1)
 for(long p=0;p<op;p++)for(int k=0;k<27;k++)for(long c=0;c<cb;c++)for(int t=0;t<2;t++){__m512i r[16];u16 b[32] ALIGNED;
  for(int n=0;n<16;n++){long o=p*32+t*16+n;if(o<O)for(int i=0;i<32;i++)b[i]=w[(o*C+c*32+i)*27+k];else memset(b,0,64);r[n]=_mm512_load_si512(b);}
  transpose16(r);u16*d=dst+(((p*27+k)*cb+c)*2+t)*512;for(int i=0;i<16;i++)_mm512_store_si512(d+i*32,r[i]);}}
INLINE __m512 vexp(__m512 x){__m512 z=_mm512_mul_ps(x,_mm512_set1_ps(1.44269504f)),n=_mm512_roundscale_ps(z,8),f=_mm512_sub_ps(z,n);__m512 p=_mm512_set1_ps(1.333355815e-3f);
 p=_mm512_fmadd_ps(p,f,_mm512_set1_ps(9.618129107e-3f));p=_mm512_fmadd_ps(p,f,_mm512_set1_ps(5.550410867e-2f));p=_mm512_fmadd_ps(p,f,_mm512_set1_ps(2.402265070e-1f));p=_mm512_fmadd_ps(p,f,_mm512_set1_ps(6.931471806e-1f));p=_mm512_fmadd_ps(p,f,_mm512_set1_ps(1.f));return _mm512_scalef_ps(p,n);}
INLINE __m512 silu(__m512 x){return _mm512_div_ps(x,_mm512_add_ps(_mm512_set1_ps(1.f),vexp(_mm512_max_ps(_mm512_min_ps(_mm512_sub_ps(_mm512_setzero_ps(),x),_mm512_set1_ps(80.f)),_mm512_set1_ps(-80.f)))));}
long packed_size(long T,long H,long W,long C){long wp=((W+15)/16)*16+2;return (T+2)*(C/32)*(H+2)*wp*32;}
// float32 picture -> bf16 blocks with one zero line around and the first and last picture repeated; act: x/rms(x) and silu before
void pack_pic(const float*x,long T,long H,long W,long C,int act,float eps,u16*P){long cb=C/32,wp=((W+15)/16)*16+2,ls=wp*32,cs=(H+2)*ls,ts=cb*cs;
#pragma omp parallel for collapse(2) schedule(static)
 for(long t=0;t<T+2;t++)for(long h=0;h<H+2;h++){long st=t<1?0:(t>T?T-1:t-1);u16*d=P+t*ts+h*ls;
  if(h==0||h==H+1){for(long c=0;c<cb;c++)memset(d+c*cs,0,ls*2);continue;}
  for(long c=0;c<cb;c++){memset(d+c*cs,0,64);memset(d+c*cs+(W+1)*32,0,(wp-W-1)*64);}
  const float*s=x+(st*H+h-1)*W*C;
  for(long w=0;w<W;w++,s+=C){__m512 q=_mm512_set1_ps(1.f);if(act){__m512 a=_mm512_setzero_ps();for(long i=0;i<C;i+=16){__m512 v=_mm512_loadu_ps(s+i);a=_mm512_fmadd_ps(v,v,a);}q=_mm512_set1_ps(1.f/sqrtf(_mm512_reduce_add_ps(a)/C+eps));}
   for(long c=0;c<cb;c++){__m512 a=_mm512_loadu_ps(s+c*32),b=_mm512_loadu_ps(s+c*32+16);if(act){a=silu(_mm512_mul_ps(a,q));b=silu(_mm512_mul_ps(b,q));}_mm512_store_si512(d+c*cs+(w+1)*32,(__m512i)_mm512_cvtne2ps_pbh(b,a));}}}}
// Y (float32 [T][H][W][O]) = conv(P) + bias, or added to what is there
void conv3(const u16*P,long T,long H,long W,long C,const u16*B,long O,const float*bias,float*Y,int add,int V){
 long cb=C/32,wt=(W+15)/16,wp=wt*16+2,ls=wp*32,cs=(H+2)*ls,ts=cb*cs,op=(O+31)/32;long off[27];for(int a=0,i=0;a<3;a++)for(int b=0;b<3;b++)for(int c=0;c<3;c++)off[i++]=a*ts+b*ls+c*32;
 long rows=V/(wt*16);if(rows<1)rows=1;if(rows*wt%2&&rows<H)rows++;long hn=(H+rows-1)/rows;
#pragma omp parallel
 {tiles_on();float S[1024] ALIGNED;
#pragma omp for collapse(2) schedule(dynamic,1)
  for(long t=0;t<T;t++)for(long hb=0;hb<hn;hb++){long h0=hb*rows,he=h0+rows<H?h0+rows:H,n=(he-h0)*wt;
   for(long p=0;p<op;p++){const u16*b=B+p*27*cb*1024;__m512 b0=_mm512_loadu_ps(bias+p*32),b1=_mm512_loadu_ps(bias+p*32+16);long left=O-p*32;__mmask16 m0=left>=16?0xffff:(1<<left)-1,m1=left>=32?0xffff:(left>16?(1<<(left-16))-1:0);
    for(long g=0;g<n;g+=2){long g1=g+1<n?g+1:g;long hA=h0+g/wt,wA=g%wt,hB=h0+g1/wt,wB=g1%wt;const u16*A0=P+t*ts+hA*ls+wA*512,*A1=P+t*ts+hB*ls+wB*512;const u16*bb=b;
     _tile_zero(0);_tile_zero(1);_tile_zero(2);_tile_zero(3);
     for(int k=0;k<27;k++){const u16*a0=A0+off[k],*a1=A1+off[k];for(long c=0;c<cb;c++,bb+=1024){_tile_loadd(4,a0+c*cs,64);_tile_loadd(6,bb,64);_tile_dpbf16ps(0,4,6);_tile_loadd(5,a1+c*cs,64);_tile_dpbf16ps(1,5,6);_tile_loadd(7,bb+512,64);_tile_dpbf16ps(2,4,7);_tile_dpbf16ps(3,5,7);}}
     _tile_stored(0,S,128);_tile_stored(1,S+512,128);_tile_stored(2,S+16,128);_tile_stored(3,S+528,128);
     for(int q=0;q<(g1>g?2:1);q++){long h=q?hB:hA,w0=(q?wB:wA)*16,e=W-w0<16?W-w0:16;float*y=Y+((t*H+h)*W+w0)*O+p*32;const float*s=S+q*512;
      for(long r=0;r<e;r++,y+=O,s+=32){__m512 a=_mm512_add_ps(b0,_mm512_load_ps(s)),c=_mm512_add_ps(b1,_mm512_load_ps(s+16));if(add){a=_mm512_add_ps(a,_mm512_maskz_loadu_ps(m0,y));c=_mm512_add_ps(c,_mm512_maskz_loadu_ps(m1,y+16));}_mm512_mask_storeu_ps(y,m0,a);if(m1)_mm512_mask_storeu_ps(y+16,m1,c);}}}}}
  _tile_release();}}
// [T][H][W][O] -> [T*a][H*b][W*b][O/(a*b*b)], the first a-1 pictures left out
void shuffle(const float*y,long T,long H,long W,long O,int a,int b,float*z){long C=O/(a*b*b),T2=T*a-(a-1),W2=W*b;
#pragma omp parallel for schedule(static)
 for(long t2=0;t2<T2;t2++){long tt=t2+a-1,t=tt/a;int i=tt%a;for(long h=0;h<H;h++)for(int j=0;j<b;j++){float*d=z+(t2*H*b+h*b+j)*W2*C;const float*s=y+((t*H+h)*W)*O;for(long w=0;w<W;w++,s+=O)for(int l=0;l<b;l++,d+=C){const float*q=s+(i*b+j)*b+l;int st=a*b*b;for(long c=0;c<C;c++)d[c]=q[c*st];}}}}
