import fs from 'fs'; const w=ms=>new Promise(r=>setTimeout(r,ms)),D='<scratch>/r7/scr/';
const t=await (await fetch('http://127.0.0.1:9334/json/new?about:blank',{method:'PUT'})).json();
const s=new WebSocket(t.webSocketDebuggerUrl); await new Promise(r=>s.onopen=r); let i=0; const P={},hosts=new Set(); s.onmessage=e=>{const m=JSON.parse(e.data); if(m.id)P[m.id](m.result??m.error); else if(m.method=='Network.requestWillBeSent')try{hosts.add(new URL(m.params.request.url).host)}catch{}};
const c=(method,params={})=>new Promise(r=>{P[++i]=r; s.send(JSON.stringify({id:i,method,params}))}); const js=async x=>(await c('Runtime.evaluate',{expression:x,returnByValue:true,awaitPromise:true})).result?.value;
const key=async(k,code,vk,text,mod=0)=>{await c('Input.dispatchKeyEvent',{type:'keyDown',key:k,code,windowsVirtualKeyCode:vk,text,modifiers:mod}); await c('Input.dispatchKeyEvent',{type:'keyUp',key:k,code,windowsVirtualKeyCode:vk,modifiers:mod}); await w(60)};
await c('Page.enable'); await c('Network.enable'); await c('Page.navigate',{url:'http://127.0.0.1:5424/r?mode=ask'}); for(let k=0;k<40;k++){await w(500); if(await js("!!document.querySelector('textarea')"))break} await w(500);
const Q='One of my sepoys came back 25 days late from leave on his own. What offence is this and what is the most I can award him myself?';
await js("document.querySelector('textarea').focus()"); await c('Input.insertText',{text:Q}); 
for(let k=0;k<12;k++){await key('Tab','Tab',9); if(await js("document.activeElement.textContent.trim()=='Ask'"))break} await key('Enter','Enter',13,'\r');
for(let k=0;k<80;k++){await w(500); if(await js("document.querySelectorAll('.ask-item').length>0"))break} await w(1000);
await js(`window.F='a[href],button:not([disabled]),input:not([disabled]),textarea,select,summary,[tabindex]:not([tabindex="-1"])';window.V=[];window.ans=document.querySelector('.ask-item').closest('main,body');
window.want=()=>[...document.querySelectorAll(F)].filter(x=>x.offsetParent&&x.checkVisibility({visibilityProperty:true})&&x.tabIndex>=0);document.querySelectorAll('.ask-item').forEach(x=>0);document.body.focus();1`);
const total=await js("want().length"); await js("document.querySelector('textarea').focus()");
let bad=[],n=0,first=null,back=false;
for(;n<total+60;n++){ await key('Tab','Tab',9); const r=await js(`(()=>{const e=document.activeElement;if(!e||e==document.body)return 'body';const k=V.indexOf(e);V.push(e);const c=getComputedStyle(e);const f=(c.outlineStyle!='none'&&parseFloat(c.outlineWidth)>0)||c.boxShadow!='none';return [k<0,f,e.tagName,(e.textContent||e.ariaLabel||'').trim().slice(0,40)]})()`); if(r=='body')continue; if(!r[0]){back=true;break} if(!r[1])bad.push(r.slice(2))}
console.log('reachable',total,'visited',await js("new Set(V).size"),'round trip',back,'no visible focus',bad.length,JSON.stringify(bad.slice(0,5)));
console.log('missed',await js("JSON.stringify(want().filter(x=>!V.includes(x)).map(x=>x.tagName+':'+x.className+':'+x.textContent.trim().slice(0,40)).slice(0,10))"));
const N=await js("window.S=[...document.querySelectorAll('summary')].filter(x=>x.checkVisibility());S.length"); let ok=0; for(let k=0;k<N;k++){await js(`S[${k}].focus()`); const a=await js(`S[${k}].parentElement.open`); await key('Enter','Enter',13,'\r'); const b=await js(`S[${k}].parentElement.open`); await key(' ','Space',32,' '); const d=await js(`S[${k}].parentElement.open`); ok+=a!=b&&a==d; if(!(a!=b&&a==d))console.log('summary fails',await js(`S[${k}].textContent.slice(0,60)`),a,b,d)}
console.log('closed parts',N,'work by Enter and Space',ok);
const u0=await js("location.href"); await js("document.querySelector('.ask-item a[href]').focus()"); await key('Enter','Enter',13,'\r'); await w(2500); console.log('link by Enter',u0.slice(21),'->',(await js("location.href")).slice(21,110),'dialog/pane',await js("[...document.querySelectorAll('img,canvas')].length"));
fs.writeFileSync(D+'after_link.png',Buffer.from((await c('Page.captureScreenshot')).data,'base64')); console.log('hosts',[...hosts]); process.exit(0)
