// Reverse the course build's Lab-only transformations on a detached copy.
const root = new URL('.',import.meta.url);
const lines = value => Array.isArray(value) ? value.join('') : value;
async function getImage(name, spec) {
  const url = new URL('files/assets/' + name, root);
  const response = await fetch(url, {credentials: 'omit', signal: AbortSignal.timeout(15000)});
  if (!response.ok) throw new Error('未能下载配图 ' + name);
  const bytes = new Uint8Array(await response.arrayBuffer());
  const sum = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  if (Array.from(sum, n => n.toString(16).padStart(2, '0')).join('') !== spec.digest) {
    throw new Error('网站配图已变更，请先核对当前版本。');
  }
  let binary = '';
  for (let i = 0; i < bytes.length; i += 16384) {
    binary += String.fromCharCode(...bytes.subarray(i, i + 16384));
  }
  return {[spec.mime]: btoa(binary)};
}

// Match the source files' multiline nbformat representation for readable reviews.
function sourceFormat(nb) {
  const split = value => typeof value === 'string' ? value.match(/[^\n]*\n|[^\n]+$/g) || [] : value;
  const cells = nb.cells.map(cell => {
    for (const output of cell.outputs || []) {
      if (output.output_type === 'stream') output.text = split(output.text);
      for (const mime of Object.keys(output.data || {})) {
        if (mime.startsWith('text/')) output.data[mime] = split(output.data[mime]);
      }
    }
    const {attachments, cell_type, execution_count, id, metadata, outputs, source, ...extra} = cell;
    return {attachments, cell_type, execution_count, id, metadata, outputs, source: split(source), ...extra};
  });
  const {metadata, nbformat, nbformat_minor} = nb;
  return {cells, metadata, nbformat, nbformat_minor};
}

// Source notebooks use Colab cell IDs. Keep labels when multiple sections
// share a cell, so the next reading-site build can restore the exact link.
function restoreNavigation(nb,entry) {
  const anchors=new Map(), ids=new Set();
  const markdown=nb.cells.filter(c=>c.cell_type==='markdown');
  const cover=markdown.find(c=>lines(c.source).trim());
  if(!cover || !/^## Contents:?[ \t]*$/m.test(lines(cover.source)))throw new Error('请保留首个 Markdown 单元格中的 Contents 目录。');
  for (const cell of markdown) {
    const labels=[...lines(cell.source).matchAll(/<a id=['"]([\w-]+)['"]><\/a>/g)].map(m=>m[1]);
    if(!labels.length)continue;
    const id=cell.metadata?.id || cell.id;
    if(!id || ids.has(id))throw new Error('章节单元格编号缺失或重复，请检查目录。');
    ids.add(id);
    for (const key of labels) {
      if(anchors.has(key))throw new Error('重复的章节锚点 #'+key);
      anchors.set(key,{id,cell,shared:labels.length>1});
    }
  }
  for (const cell of markdown) {
    let src=lines(cell.source);
    if (entry.otherPart) {
      src=src.replace(/https:\/\/qiuzhen(?:python|course)\.github\.io\/python4data-26fall\/lite\/lab\/index\.html\?path=lecture-24-part-[12]\.ipynb&section=sec[12]/g,entry.otherPart);
    }
    cell.source=src.replace(/\]\(#([\w-]+)\)/g,(whole,key)=>{
      const target=anchors.get(key);
      if(!target){
        if (cell===cover)throw new Error('目录链接缺少目标 #'+key+'，请检查后再提交。');
        return whole;
      }
      target.cell.metadata.id=target.id;
      return '](#scrollTo='+target.id+(target.shared?' "anchor:'+key+'"':'')+')';
    });
  }
}

export async function prepareNotebook(nb,entry) {
  const images=new Map();
  delete nb.metadata.course_slides_only;
  delete nb.metadata.python4data_revision;
  if(entry.kernel.kernelspec)nb.metadata.kernelspec=entry.kernel.kernelspec;
  else delete nb.metadata.kernelspec;
  if(entry.kernel.language_info)nb.metadata.language_info=entry.kernel.language_info;
  restoreNavigation(nb,entry);
  for(const cell of nb.cells){
    delete cell.metadata.course_colab_only;
    if(cell.cell_type!=='markdown')continue;
    const src=lines(cell.source);
    if(src.includes('](attachment:'))throw new Error('新增配图需先发布为课程 HTTPS 图片并保留原图附件，以便 Colab 读取。已保留本地修改。');
    for(const m of src.matchAll(/(?:!\[[^\n]*?\]\(\s*<?|<img\b[^>]*?\bsrc=["'])(https:\/\/qiuzhen(?:python|course)\.github\.io\/python4data-26fall\/lite\/files\/assets\/([\w.%-]+))/g)){
      const name=m[2];
      if(!Object.hasOwn(entry.images,name))throw new Error('请核对配图 '+name+'，当前仅支持已发布的课程配图。');
      if(!images.has(name))images.set(name,getImage(name,entry.images[name]));
      // Process images in order to keep memory bounded on large notebooks.
      const bundle=await images.get(name);
      const attachments=cell.attachments??={};
      if(Object.hasOwn(attachments,name)&&JSON.stringify(attachments[name])!==JSON.stringify(bundle))throw new Error('附件名称冲突，请核对 '+name);
      attachments[name]=bundle;
    }
  }
  const content=JSON.stringify(sourceFormat(nb),null,1)+'\n';
  if(new TextEncoder().encode(content).length>10*1024*1024)throw new Error('原稿超过 10 MiB，请精简大体积输出后重试。');
  return {content,images:images.size};
}
