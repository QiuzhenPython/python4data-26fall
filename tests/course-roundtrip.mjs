// Run after build.sh. Use only local files for all image lookups.
import fs from 'node:fs';
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
const lite=resolve('_build/html/lite');
const source=fs.readFileSync('assets/publish-notebook.js','utf8').replace("new URL('.',import.meta.url)","new URL('https://example.test/lite/')");
const {prepareNotebook}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
globalThis.fetch=async url=>new Response(fs.readFileSync(lite+new URL(url).pathname.slice(5)));
const manifests=fs.readdirSync(lite).filter(f=>f==='notebook-versions.json'||/^lecture-\d+-preview.json$/.test(f));
let count=0,images=0,failed=0;
for(const name of manifests){
 const {paths,sources}=JSON.parse(fs.readFileSync(lite+'/'+name));
 for(const [p,filename] of Object.entries(paths)){
  const entry=sources[p];
  try{
   const nb=JSON.parse(fs.readFileSync(lite+'/files/'+filename));
   const expected=structuredClone(nb);
   const res=await prepareNotebook(nb,entry);
   const draft=JSON.parse(res.content);
   assert.equal(draft.cells.length,expected.cells.length);
   assert(!draft.metadata.course_slides_only);
   assert(res.content.includes('#scrollTo='),'missing Colab navigation');
   assert(!res.content.includes('/lite/lab/index.html?path=lecture-24-part-'));
   assert.equal(res.images,Object.keys(entry.images).length);
   for(const [i,c] of draft.cells.entries()){
    assert.deepEqual(c.outputs?.map(o=>o.output_type),expected.cells[i].outputs?.map(o=>o.output_type));
    assert.deepEqual(c.metadata.slideshow,expected.cells[i].metadata.slideshow);
    assert(!('course_colab_only' in c.metadata));
    if(c.cell_type==='code')assert.equal([].concat(c.source).join(''),[].concat(expected.cells[i].source).join(''));
   }
   if(process.env.ROUNDTRIP_OUTPUT)fs.writeFileSync(process.env.ROUNDTRIP_OUTPUT+'/'+entry.path.split('/').pop(),res.content);
   count++;images+=res.images;
  }catch(e){failed++;console.log('FAIL',p,e.message.slice(0,130))}
 }
}
console.log({count,images,failed});
assert.equal(failed,0);
