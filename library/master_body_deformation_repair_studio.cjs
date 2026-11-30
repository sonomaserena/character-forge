// Existing Studio, separately hash-registered in-memory test fixture. No production viewer changes.
// Run with Studio on 8765: node library/master_body_deformation_repair_studio.cjs
const fs=require('fs'),path=require('path'),assert=require('assert/strict');
const {createHash}=require('crypto'),{chromium}=require('playwright');
const root=path.resolve(__dirname,'..'),out=path.join(__dirname,'master-body-deformation-repair');
const pin='f4f1853ccfb03cbb709e52abd13a30c8b4b685076b16db5a001467f74ee59b84';
const sha=b=>createHash('sha256').update(b).digest('hex');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:'/usr/bin/chromium',args:['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
 const page=await browser.newPage({viewport:{width:1280,height:900}});const errors=[];page.on('pageerror',e=>errors.push(String(e)));
 const records=[];
 for(const [name,file] of [['C3','library/facial-construction/C3-face.glb'],['D2','library/master-body-deformation-repair/D2-face.glb']]){
  const bytes=fs.readFileSync(path.join(root,file)),hash=sha(bytes);
  // Register exact fixture bytes before loading. Preserve unknown-file checks and the original light/material path.
  const source=fs.readFileSync(path.join(root,'studio/viewer.js'),'utf8');assert(source.includes(pin));
  const fixture=source.replace(pin,hash)+'\nwindow.cfTest=()=>({model,scene,camera,orbit,renderer,mixer,clips});';
  await page.route('**/viewer.js',route=>route.fulfill({contentType:'text/javascript',body:fixture}));
  await page.route('**/C3-face.glb',route=>route.fulfill({contentType:'model/gltf-binary',body:bytes}));
  await page.goto('http://127.0.0.1:8765/');await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('review candidate'));
  assert((await page.locator('#hash').textContent()).includes(hash));
  const clips=await page.locator('#clip option').allTextContents();assert.equal(clips.length,8);
  const samples=[];
  for(const clip of clips){
   await page.selectOption('#clip',{label:clip});await page.click('#replay');await page.waitForTimeout(100);
   const advancing=await page.locator('#scrub').inputValue();assert(Number(advancing)>0);
   await page.click('#play');
   const t=clip==='Blink'?.35:clip==='Wink'?.4:.5;
   await page.locator('#scrub').evaluate((e,t)=>{e.value=t;e.dispatchEvent(new Event('input'));},t);
   const values=await page.evaluate(()=>{const m=cfTest().model;return Object.fromEntries(['eyeLeft','eyeRight','mouth'].map(n=>[n,m.getObjectByName(n).morphTargetInfluences]));});
   if(clip==='Blink'){assert(Math.abs(values.eyeLeft[0]-1)<1e-6);assert(Math.abs(values.eyeRight[0]-1)<1e-6);}
   if(clip==='Wink'){assert.equal(values.eyeLeft[0],0);assert(Math.abs(values.eyeRight[0]-1)<1e-6);}
   samples.push({clip,time:t,values});
  }
  await page.selectOption('#clip',{label:'Neutral'});
  for(const pose of ['Rest','Seated','Glasses','Tea','Wave']){
   await page.selectOption('#pose',{label:pose});
   for(const [view,angle] of [['front',0],['profile',Math.PI/2],['three-quarter',Math.PI/4]]){
    await page.click('[data-view="Full"]');
    await page.evaluate(angle=>{const {camera,orbit}=cfTest();const delta=camera.position.clone().sub(orbit.target);const r=delta.length();camera.position.copy(orbit.target).add({x:r*Math.sin(angle),y:0,z:r*Math.cos(angle)});orbit.update();},angle);
    await page.waitForTimeout(80);await page.locator('#viewport').screenshot({path:path.join(out,`studio-${name}-${pose}-${view}.png`)});
   }
  }
  await page.click('[data-view="Face"]');await page.selectOption('#clip',{label:'Wink'});
  await page.locator('#scrub').evaluate(e=>{e.value=.4;e.dispatchEvent(new Event('input'));});await page.waitForTimeout(100);
  await page.screenshot({path:path.join(out,`studio-${name}-wink.png`)});
  records.push({name,path:file,sha256:hash,fixture_viewer_sha256:sha(Buffer.from(fixture)),clips,samples});
  await page.unrouteAll();
 }
 assert.deepEqual(errors,[]);fs.writeFileSync(path.join(out,'studio-validation.json'),JSON.stringify({method:'Playwright Chromium SwiftShader; exact-byte hash-registered test instance; unchanged lights and unknown-file checks',records,errors},null,2)+'\n');await browser.close();
})().catch(e=>{console.error(e);process.exitCode=1;});
