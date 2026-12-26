import {bundle} from '@remotion/bundler';
import {renderStill,renderMedia,selectComposition} from '@remotion/renderer';
import {chromium} from 'playwright';
import {existsSync,mkdirSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {execFileSync} from 'node:child_process';
import {starts,length,captions} from './scenes.mjs';
const shortDir='output/social/2026-12-26/04-youtube-chai-short/', xDir='output/social/2026-12-26/05-x-live-launch/';
const assets='video/public/launch/', work='video/.work/';
for(const path of [shortDir,xDir,work])mkdirSync(path,{recursive:true});
const stamp=t=>new Date(Math.round(t*1000)).toISOString().slice(11,23).replace('.',',');
writeFileSync(shortDir+'captions.srt',captions.map(([a,b,line],i)=>[i+1,stamp(a)+' --> '+stamp(b),line,''].join('\n')).join('\n'));
const raw=work+'chai.mp4';
if (!process.argv.includes('--audio-only')) {
const serveUrl=await bundle({entryPoint:resolve('video/launch/short.jsx'),publicDir:resolve('video/public')});
const path=chromium.executablePath(),shell=path.replace(/chromium-(\d+).*/,'chromium_headless_shell-$1/chrome-headless-shell-mac-arm64/chrome-headless-shell');
const common={serveUrl,browserExecutable:existsSync(shell)?shell:path,logLevel:'error'};
const composition=await selectComposition({...common,id:'Chai'});
const social=await selectComposition({...common,id:'Social'});
await renderStill({...common,composition:social,frame:0,output:xDir+'x-launch.png',imageFormat:'png'});
await renderStill({...common,composition:{...composition,props:{cover:true}},frame:80,scale:2,output:shortDir+'short-cover.png',imageFormat:'png'});
await renderMedia({...common,composition,codec:'h264',crf:16,muted:true,concurrency:4,outputLocation:raw});
}
// Decode each line separately so MP3 time bases cannot shift the mix.
const rate=48000;
const pcm=Buffer.alloc(length*rate*2);
for(const [i,start] of starts.entries()){
  const bytes=execFileSync('ffmpeg',['-v','error','-i',assets+'line'+i+'.mp3','-af','loudnorm=I=-17:TP=-2:LRA=8','-ar',String(rate),'-ac','1','-f','s16le','pipe:1']);
  const at=Math.round(start*rate)*2;
  if(!bytes.length||at+bytes.length>Math.round((starts[i+1]??length)*rate)*2)throw Error('Check speech timing at line '+i);
  bytes.copy(pcm,at);
}
const movie=shortDir+'bahi-khata-chai.mp4';
execFileSync('ffmpeg',['-v','error','-nostdin','-y','-i',raw,'-f','s16le','-ar',String(rate),'-ac','1','-i','pipe:0','-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-aac_coder','fast','-b:a','128k','-movflags','+faststart',movie],{input:pcm});
const audio=execFileSync('ffprobe',['-v','error','-select_streams','a:0','-show_entries','stream=duration','-of','csv=p=0',movie]);
if(Math.abs(Number(audio)-length)>.05)throw Error('Audio length mismatch');
