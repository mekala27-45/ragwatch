import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdtempSync,rmSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';

const read=file=>readFileSync(new URL('../docs/'+file,import.meta.url),'utf8');
const escapeHTML=source=>source.replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;');
const escaped=escapeHTML(read('scenarios.html'));
const lab=escapeHTML(read('index.html')
  .replace('<link rel="stylesheet" href="lab.css">',()=>'<style>'+read('lab.css')+'</style>')
  .replace(/<script defer src="(?:pairs|lab)\.js"><\/script>/g,'')
  .replace('</body>',()=>'<script>'+read('pairs.js')+'\n'+read('lab.js')+'</script></body>'));
function exercise() {
  const doc=document.querySelector('iframe').contentDocument;
  const get=id=>doc.getElementById(id);
  const check=(ok,reason)=>{ if(!ok) throw Error(reason); };
  const fits=()=>doc.documentElement.scrollWidth<=doc.documentElement.clientWidth+1;
  check(fits() && get('verdictPill').textContent==='Watch','initial sample');
  check(get('exceeds').textContent.startsWith('5 of 5'),'sample threshold');
  get('tolerance').value='250';
  get('tolerance').dispatchEvent(new doc.defaultView.Event('input'));
  check(get('exceeds').textContent.startsWith('1 of 5') && get('verdictPill').textContent==='Watch','strict cutoff');
  doc.querySelector('[data-case="q3"]').click();
  check(doc.querySelectorAll('.cluster.linked').length===2,'overlap');
  get('clusters').firstChild.click();
  check(doc.querySelectorAll('.cluster.linked').length===0 && doc.querySelectorAll('.case.hit').length===2,'trace examples');
  doc.querySelector('[data-scenario="regression"]').click();
  check(get('verdictPill').textContent==='Regression' && get('exceeds').textContent.startsWith('0 of 5'),'update');
  doc.querySelector('[data-scenario="stable"]').click();
  check(get('statCases').textContent==='48' && doc.querySelectorAll('.case.hit').length===0,'clear marks');
  check(fits(),'horizontal overflow');
  const app=document.querySelectorAll('iframe')[1].contentDocument;
  const field=id=>app.getElementById(id);
  check(field('verdict').textContent==='Watch','paired sample');
  check(field('failed').textContent==='4 of 8 flagged','failure count');
  check(app.documentElement.scrollWidth<=app.documentElement.clientWidth+1,'paired plot overflow');
  app.querySelector('[data-pair="planted"]').click();
  check(field('verdict').textContent==='Regression','planted pair');
  app.querySelector('[data-pair="control"]').click();
  check(field('verdict').textContent==='Stable','identical runs');
}
for(const width of [360,1360]) {
  test('standalone browser at '+width+'px',{skip:process.env.GITHUB_ACTIONS!=='true'},()=>{
    const dir=mkdtempSync(join(tmpdir(),'retrieval-view-'));
    try {
      const page=join(dir,'exercise.html');
      writeFileSync(page,'<!doctype html><meta charset="utf-8"><output id="result">waiting</output>'+
        '<iframe height="920" width="'+width+'" srcdoc="'+escaped+'"></iframe>'+
        '<iframe height="920" width="'+width+'" srcdoc="'+lab+'"></iframe><script>'+
        exercise.toString()+';window.onload=()=>{try{exercise();document.querySelector("output").textContent="passed"}'+
        'catch(e){document.querySelector("output").textContent=e.message}}</script>');
      const dom=execFileSync('google-chrome',['--headless','--disable-background-networking',
        '--user-data-dir='+join(dir,'profile'),'--dump-dom',pathToFileURL(page).href],
        {encoding:'utf8',timeout:45000,maxBuffer:4_000_000});
      assert.equal(dom.match(/<output id="result">([^<]*)<\/output>/)?.[1],'passed',dom.slice(0,250));
    } finally {rmSync(dir,{recursive:true,force:true});}
  });
}
