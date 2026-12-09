// Rendu de scene.html en MP4 (1080x1920, 30 i/s) : node render.js sortie.mp4 [audio.wav] | node render.js --stills dossier t1,t2,...
const {chromium}=require('playwright');const {spawn}=require('child_process');const path=require('path');const fs=require('fs');
const FPS=30;
(async()=>{
  const args=process.argv.slice(2);
  const browser=await chromium.launch({args:['--allow-file-access-from-files']});
  const page=await browser.newPage({viewport:{width:1080,height:1920}});
  page.on('pageerror',e=>{console.error('ERREUR page:',e.message);process.exitCode=1;});
  await page.goto('file://'+path.join(__dirname,'scene.html'));
  await page.evaluate(()=>document.fonts.ready);await page.evaluate(()=>window.ready);
  const grab=async t=>Buffer.from((await page.evaluate(t=>{render(t);return document.getElementById('c').toDataURL('image/jpeg',0.93);},t)).split(',')[1],'base64');
  if(args[0]==='--stills'){
    fs.mkdirSync(args[1],{recursive:true});
    for(const t of args[2].split(',').map(Number))fs.writeFileSync(path.join(args[1],`t${t.toFixed(2)}.jpg`),await grab(t));
  }else{
    const out=args[0], wav=args[1];
    const dur=await page.evaluate(()=>window.DURATION);const n=Math.round(dur*FPS);
    const ff=spawn('ffmpeg',['-y','-loglevel','error','-f','image2pipe','-framerate',String(FPS),'-c:v','mjpeg','-i','-',
      ...(wav?['-i',wav]:['-f','lavfi','-i','anullsrc=channel_layout=stereo:sample_rate=44100']),
      '-map','0:v','-map','1:a','-shortest','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
      '-c:v','libx264','-preset','medium','-crf','19','-profile:v','high','-level','4.1',
      '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv',
      '-r',String(FPS),'-c:a','aac','-b:a','160k','-movflags','+faststart',out],{stdio:['pipe','inherit','inherit']});
    const done=new Promise(r=>ff.on('close',r));
    for(let i=0;i<n;i++){const b=await grab(i/FPS);if(!ff.stdin.write(b))await new Promise(r=>ff.stdin.once('drain',r));}
    ff.stdin.end();const code=await done;if(code)throw new Error('ffmpeg '+code);
    console.log('OK',out,n,'images');
  }
  await browser.close();
})();
