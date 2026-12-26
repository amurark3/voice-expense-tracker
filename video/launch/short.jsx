import React from 'react';
import { AbsoluteFill,Composition,registerRoot,useCurrentFrame,staticFile,Img,spring } from 'remotion';
import '@fontsource-variable/dm-sans';
import '@fontsource/fraunces/600.css';
import '@fontsource/fraunces/600-italic.css';
import {Chai,Star,Auto,Mic,paper,gold,ink,red} from '../src/art';
import icon from '../../brand/icon.svg';
import logo from '../../app/static/lettering.svg';
import taps from '../public/launch/taps.json';
import {length,captions} from './scenes.mjs';
const rise=(s)=>spring({fps:30,frame:Math.max(0,s*30),config:{damping:16,stiffness:180}});
const at=(left,top,width,height)=>({position:'absolute',left,top,width,height});
const center={display:'flex',justifyContent:'center',alignItems:'center'};
const title={fontFamily:'Fraunces,Georgia,serif',lineHeight:1.03,fontWeight:600,letterSpacing:'-.048em'};
const base={fontFamily:'DM Sans Variable, sans-serif',fontWeight:680,color:ink,backgroundColor:paper};
const label={fontSize:33,letterSpacing:4,fontWeight:850,textTransform:'uppercase',color:red};
const ledger={backgroundImage:'repeating-linear-gradient(transparent 0 71px,#73593816 71px 73px)'};
const brand=<div style={{...center,fontSize:52,gap:20,letterSpacing:-2,fontWeight:850}}><Img src={icon} width={78}/>Bahi Khata</div>;
function Intro({t}){
 return <AbsoluteFill style={{...ledger,textAlign:'center'}}>
   <div style={at(0,185,1080)}>{brand}</div>
   <div style={{...at(0,385,1080),...title,fontSize:122}}>How did <span style={{fontFamily:'DM Sans Variable',fontWeight:830}}>₹40</span><br/>become <i style={{color:red,fontFamily:'DM Sans Variable',fontWeight:830}}>₹400?</i></div>
   <div style={{...at(110,810,860),display:'grid',gridTemplateColumns:'repeat(5,1fr)',gap:'38px 4px',background:'#ffe4a1',padding:'62px 32px',borderRadius:54,transform:'rotate(-3deg)',boxShadow:'0 14px 0 #e1ac42'}}>
     {Array.from({length:10},(_,i)=><div key={i} style={{transform:'scale('+rise(t+.06-i*.177)+')'}}><Chai t={t+i} size={142}/></div>)}
   </div>
   <Star x={73} y={680} t={t} s={83}/><Star x={908} y={292} s={65} color={red} t={t}/>
   <div style={{...at(0,1408,1080),...label,fontSize:36,opacity:rise(t-1.88)}}>Ten cups of chai</div>
 </AbsoluteFill>
}
const cues=[
 [3.1,'week','One month.',null],
 [5.1,'month','Tea and snacks','month'],
 [6.92,'chai','10 cups × ₹40','chai'],
 [12.62,'clear','Find the peak','clear'],
 [14.42,'day','24 December','day'],
];
function Month({t}){
 const i=cues.findLastIndex(([s])=>s<=t),[s,file,head]=cues[i];
 const scale=1.48+.025*Math.sin(t*1.9);
 const anim=rise(t-3.1);
 const q=cues.find(([start,,_,key])=>key&&t>start-.32&&t<start+.33);
 const phase=q?(t-q[0]+.32)/.65:0;
 const [x,y]=q?taps[q[3]]:[0,0];
 return <AbsoluteFill style={{...ledger,textAlign:'center'}}>
   <div style={{...at(0,104,1080),...label}}>Bahi Khata</div>
   <div style={{...at(0,171,1080),...title,fontSize:96,transform:'translateY('+((1-rise(t-s+.03))*34)+'px)'}}>{head}</div>
   <div style={{...at(-110,368,1300,1200),background:'#ffe4a1',borderRadius:'50%',border:'5px dashed #fff5d3'}}/>
   <div style={{...at(345,536,390,810),background:paper,transform:'translateY('+((1-anim)*260)+'px) scale('+scale+')',boxShadow:'0 0 0 10px #181722,0 0 0 13px #625a4d,11px 22px 28px #3c111b42',borderRadius:28,overflow:'hidden'}}>
     <Img style={{width:'100%'}} src={staticFile('launch/'+file+'.png')}/>
     {q&&<div style={{...at(x-37,y-37,74,74),borderRadius:'50%',border:'5px solid '+gold,background:'#ffc13c66',transform:'scale('+(.2+phase*1.2)+')',opacity:Math.min(1,2-phase*2)}}/>}
   </div>
   <Star x={94} y={631} t={t} s={64} color={red}/>
   <Star x={851} y={1093} t={t} s={79} color={red}/>
   {i===2&&<div style={{...at(37,1170,245),transform:'scale('+rise(t-7.5)+') rotate(-10deg)'}}><Chai t={t} size={220}/></div>}
   {i===4&&<div style={{...at(10,1180,312),transform:'scale('+rise(t-16.6)+') rotate(-6deg)'}}><Auto t={t} size={300}/></div>}
 </AbsoluteFill>
}
function Film({cover=false}){
 const frame=useCurrentFrame(); const t=cover?2.68:frame/30;
 const cap=captions.find(([a,b])=>t>=a&&t<b);
 return <AbsoluteFill style={{...base,overflow:'hidden'}}>
  {t<3.1?<Intro t={t}/>:t<19.6?<Month t={t}/>:<AbsoluteFill style={{...center,flexDirection:'column',background:red,color:paper}}>
    <div style={{position:'absolute',inset:36,border:'3px dashed #fff9ed9e',borderRadius:42}}/>
    <Img src={logo} width={711} style={{transform:'scale('+rise(t-19.6)+')'}}/>
    <div style={{...title,fontSize:115,marginTop:84}}>Try it <i style={{color:gold}}>today.</i></div>
    <div style={{fontSize:45,marginTop:56}}>bahi-khata-fjir.onrender.com</div>
    <Star x={65} y={496} s={76} t={t}/><Star x={914} y={936} s={65} t={t}/>
  </AbsoluteFill>}
  {!cover&&cap&&<div style={{...at(65,1614,910),...center}}><div style={{fontSize:48,padding:'17px 32px 22px',borderRadius:26,background:ink,color:'white',textAlign:'center',textWrap:'balance',lineHeight:1.15}}>{cap[2]}</div></div>}
  {[3.1,19.6].map(s=>Math.abs(t-s)<.24&&<AbsoluteFill key={s} style={{background:gold,transform:'translateY('+((t-s)*470)+'%)'}}/>)}
 </AbsoluteFill>
}
function X(){
 return <AbsoluteFill style={{...base,...ledger,overflow:'hidden'}}>
  <div style={{...at(103,86,490),...center,justifyContent:'start'}}>{brand}</div>
  <div style={{...at(99,242,827),...title,fontSize:109}}>Say what<br/>you <i style={{color:red}}>spent.</i></div>
  <div style={{...at(105,517,800),fontSize:46,letterSpacing:-1.4}}>Now live in 11 languages.</div>
  <div style={{...at(100,638,690,154),...center,gap:30,justifyContent:'start'}}><Mic size={130}/><Chai t={1} size={134}/><Auto t={1} size={242}/></div>
  <div style={{...at(781,-12,910,910),borderRadius:'50%',background:'#ffe4a1'}}/>
  <div style={{...at(1023,59,376,781),transform:'rotate(4deg)',borderRadius:40,overflow:'hidden',boxShadow:'0 0 0 13px #141322,13px 25px 40px #63220e60'}}>
    <Img src={staticFile('launch/month.png')} width={376}/>
  </div>
  <Star x={840} y={245} t={1} s={75} color={red}/><Star x={1471} y={640} t={1} s={55} color={red}/>
 </AbsoluteFill>
}
const Root=()=> <>
 <Composition id="Chai" component={Film} durationInFrames={length*30} width={1080} height={1920} fps={30}/>
 <Composition id="Social" component={X} durationInFrames={1} width={1600} height={900} fps={30}/>
</>;
registerRoot(Root);
