"""Static CSS and JS strings for plan.html (no external requests)."""

CSS = """
:root{color-scheme:light dark;--bg:#fafaf8;--fg:#222222;--muted:#66665f;--line:#d8d8d2;--link:#b4b4ab;--card:#ffffff;--done:#2e9e5b;--done-text:#1f7a43;
--doing:#2f6fdb;--blocked:#c23030;--todo:#8a8a82;--skipped:#8a8a82;--warn:#c98a00;--on-warn:#000000;--on-bad:#ffffff;
--need:#1f5fbf;--needbg:#eef3fb}
@media(prefers-color-scheme:dark){:root{--bg:#161616;--fg:#e8e8e4;--muted:#a6a6a0;--line:#3a3a36;--link:#5e5e57;--card:#1f1f1d;
--done:#4cc383;--done-text:#4cc383;--doing:#6b9cf5;--blocked:#f06b6b;--todo:#8d8d85;--skipped:#8d8d85;--warn:#e8b23a;
--on-warn:#000000;--on-bad:#000000;--need:#8ab4f8;--needbg:#1b2330}}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,sans-serif;overflow-wrap:anywhere}
main{max-width:760px;margin:0 auto;padding:28px 16px 80px}
h1{font-size:1.5rem;margin:0 0 4px}
.story{font-size:1rem;margin:4px 0}
.goal{color:var(--muted);margin:0 0 8px}
.prog{margin:24px 0 0}
.meta{color:var(--muted);font-size:.85rem;margin-top:8px}
.bar{height:6px;background:var(--line);border-radius:3px;overflow:hidden;margin:8px 0}
.bar i{display:block;height:100%;background:var(--done)}
.banner{background:var(--warn);color:var(--on-warn);border-radius:8px;padding:8px 14px;margin:10px 0;font-size:.92rem}
.need{background:var(--needbg);border:1px solid var(--need);border-left:6px solid var(--need);border-radius:8px;padding:14px 18px;margin:20px 0}
.need h2{margin:0 0 8px;font-size:1.05rem;color:var(--need)}
.need ul{list-style:none;margin:0;padding:0}
.need li{padding:8px 0;border-top:1px solid var(--line)}
.need li:first-child{border-top:0}
.say{display:block;color:var(--muted);font-size:.85rem;margin-top:6px}
.since{border-top:1px solid var(--line);margin:28px 0 0;padding-top:8px;font-size:.9rem}
.since>summary{cursor:pointer;color:var(--muted)}
.since ul{margin:4px 0 0;padding-left:18px}
.since select{font:inherit;font-size:.85rem;background:var(--card);color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:1px 6px;margin:6px 0 0;display:block}
.decided{margin:20px 0 0}
.decided h2{font-size:1rem;margin:0 0 4px}
.decided ul{list-style:none;padding:0;margin:0}
.decided li{padding:3px 0}
.phase{margin:22px 0 0}
.phase>summary{cursor:pointer;font-weight:600;font-size:.98rem;padding:4px 0}
.phase[open]>summary{font-size:1.3rem}
.sh{display:block}
.count{color:var(--muted);font-weight:400;font-size:.85rem;margin-left:10px}
.marks{display:block;margin-top:2px;font-weight:400}
.mark{display:inline-block;max-width:100%;font-size:.75rem;border-radius:4px;padding:1px 8px;margin:2px 6px 2px 0;overflow-wrap:anywhere}
.mark.warn{background:var(--warn);color:var(--on-warn)}
.mark.bad{background:var(--blocked);color:var(--on-bad)}
ol.flow{list-style:none;margin:8px 0 0 9px;padding:0 0 0 22px;border-left:3px solid var(--link)}
ol.flow>li{position:relative;margin:0;padding:4px 0}
.step>summary{cursor:pointer;padding:2px 0;list-style:none}
.step>summary::-webkit-details-marker{display:none}
.r1,.r2,.r3{display:block}
.r2{color:var(--muted);font-size:.75rem}
.r2>*{margin-right:10px}
.dot{position:absolute;left:-31px;top:10px;width:16px;height:16px;border-radius:50%;border:2px solid var(--todo);background:var(--bg)}
.st-done .dot{background:var(--done);border-color:var(--done)}
.st-doing .dot{border-color:var(--doing);background:linear-gradient(90deg,var(--doing) 50%,var(--bg) 50%);animation:pulse 2s ease-in-out infinite}
.st-blocked .dot{border-radius:3px;border-color:var(--blocked);background:var(--blocked)}
.st-blocked .dot::after{content:"\\00d7";position:absolute;left:0;top:0;width:12px;line-height:12px;text-align:center;color:var(--on-bad);font-weight:700;font-size:14px}
.st-superseded .dot{border-style:dotted;border-color:var(--skipped)}
.st-superseded .title{color:var(--muted);text-decoration:line-through}
.st-skipped .dot{border-style:dashed;border-color:var(--skipped)}
.st-skipped .title{color:var(--muted)}
@keyframes pulse{50%{opacity:.4}}
.title{font-weight:500}
.word{color:var(--muted);font-size:.78rem;margin-left:8px}
.flag{display:inline-block;background:var(--warn);color:var(--on-warn);border-radius:50%;width:16px;height:16px;line-height:16px;text-align:center;font-size:.7rem;font-weight:700;margin-left:8px}
.why{color:var(--blocked);font-size:.82rem}
.tags{margin:0 0 6px}
.tag{display:inline-block;background:var(--warn);color:var(--on-warn);border-radius:4px;font-size:.75rem;padding:1px 8px;margin:2px 6px 2px 0}
.later{display:inline-block;border:1px solid var(--muted);color:var(--muted);border-radius:4px;font-size:.72rem;padding:0 6px;margin:2px 6px 2px 0}
.id{color:var(--muted);font-size:.72rem;font-weight:400}
.body{margin:4px 0 8px;padding:10px 14px;background:var(--card);border:1px solid var(--line);border-radius:8px;font-size:.92rem}
.body p{margin:3px 0}
.body b{color:var(--muted);font-weight:600}
.chip,code{font:.78rem ui-monospace,Menlo,monospace;background:var(--bg);border:1px solid var(--line);border-radius:4px;padding:0 6px;margin:2px 4px 2px 0;overflow-wrap:anywhere}
.chip{display:inline-block}
.pill{display:inline-block;font-size:.75rem;border-radius:10px;padding:0 8px;margin-right:4px;border:1px solid var(--line)}
.pill.ok{color:var(--done-text);border-color:var(--done-text)}
.pill.rep{color:var(--fg);border:1px solid var(--warn)}
.chk.ok{color:var(--done-text)}
.decs{margin-top:32px;border-top:1px solid var(--line);padding-top:8px}
.decs>summary{cursor:pointer;font-weight:600;padding:4px 0}
.decs ul{list-style:none;padding:0;margin:8px 0}
.decs li{padding:5px 0}
.old{text-decoration:line-through;color:var(--muted)}
.muted{color:var(--muted)}
.steptable{margin:6px 0 0;font-size:.88rem}
.steptable>summary,.weak>summary{cursor:pointer;color:var(--muted)}
.steptable table{width:100%;border-collapse:collapse;table-layout:fixed;margin-top:6px}
.steptable th,.steptable td{border-top:1px solid var(--line);padding:6px;text-align:left;vertical-align:top;overflow-wrap:anywhere}
.steptable th:first-child{width:2.6em}
.steptable th:nth-child(2){width:40%}
.weak{margin-top:20px}
@media(max-width:600px){
.steptable table,.steptable tbody,.steptable tr,.steptable td{display:block;width:auto}
.steptable thead{display:none}
.steptable tr{border-top:1px solid var(--line);padding:6px 0}
.steptable td{border:0;padding:1px 0}
.steptable td[data-l]::before{content:attr(data-l) ": ";color:var(--muted);font-weight:600}
}
.owner{color:var(--muted);font-size:.85rem;margin:0 0 4px}
.heads{margin:14px 0 6px}
.hrow{margin:0;font-size:1.1rem;line-height:1.3;white-space:nowrap}
.hrow b{font-size:2rem;font-weight:700;margin-right:.4em}
.hrow.bad b{color:var(--blocked)}
.note{font-size:.82rem;color:var(--muted);margin:2px 0 0}
.note>summary{cursor:pointer}
.note p{margin:4px 0}
.ago{color:var(--muted)}
.replaced{font-style:italic}
.views{margin:12px 0 0}
.views a{display:inline-block;padding:2px 14px;border:1px solid var(--muted);border-radius:14px;color:var(--fg);text-decoration:none;margin-right:6px;font-size:.9rem}
.views a.on{background:var(--fg);color:var(--bg)}
#board{display:none}
body.view-board #board{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px;align-items:start;margin-top:20px}
body.view-board #flow{display:none}
body.view-board main{max-width:1100px}
.col{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px}
.col h3{font-size:1rem;margin:0 0 6px}
.col .n{color:var(--muted);font-weight:400;font-size:.8rem;margin-left:8px}
.card{border:1px solid var(--line);border-radius:6px;padding:6px 8px;margin:6px 0;background:var(--bg)}
.card>summary{cursor:pointer;list-style:none}
.card>summary::-webkit-details-marker{display:none}
.card .body{border:0;background:none;padding:6px 0 0;margin:0}
.ptag{color:var(--muted)}
.skipped{margin-top:10px}
.skipped>summary{cursor:pointer;color:var(--muted);font-size:.9rem}
"""

JS = """
(function(){
var L=null,P='planviz:'+location.pathname,S={},now=Date.now();
try{L=window.localStorage;L.setItem(P+'probe','1');L.removeItem(P+'probe')}catch(e){L=null}
function get(k){try{return L?L.getItem(P+k):null}catch(e){return null}}
function put(k,v){try{if(L)L.setItem(P+k,String(v))}catch(e){}}
try{S=JSON.parse(get('open')||'{}')}catch(e){S={}}
document.querySelectorAll('details[data-k]').forEach(function(d){
 var k=d.getAttribute('data-k');
 if(k in S)d.open=S[k];
 d.addEventListener('toggle',function(){S[k]=d.open;put('open',JSON.stringify(S))});
});
function setView(v){
 if(document.body)document.body.className=v==='board'?'view-board':'';
 document.querySelectorAll('.views a[data-view]').forEach(function(a){a.className=a.getAttribute('data-view')===v?'on':''});
}
var view=get('view')||(/board/.test(location.hash||'')?'board':'flow');
setView(view);
document.querySelectorAll('[data-view]').forEach(function(a){
 a.addEventListener('click',function(e){e.preventDefault();var v=a.getAttribute('data-view');put('view',v);setView(v);
  try{location.hash=v}catch(x){}});
});
var ago=document.querySelectorAll('.ago');
function tick(){ago.forEach(function(el){var s=Math.max(0,Math.round((Date.now()-Date.parse(el.getAttribute('data-t')))/1000));
 el.textContent='Page refreshed '+(s<60?s+'s':s<3600?Math.round(s/60)+'m':Math.round(s/3600)+'h')+' ago'})}
if(ago.length){tick();setInterval(tick,1000)}
var seen=+get('seen')||0,since=+get('since')||now,fallback=!L||!seen;
if(seen&&now-seen>600000)since=seen;
put('since',since);put('seen',now);
var box=document.getElementById('since'),list=document.getElementById('slist'),log=[];
try{log=JSON.parse(box.getAttribute('data-log')||'[]')}catch(e){log=[]}
function show(from){
 box.children.length=0;
 list.innerHTML='';
 var items=log.filter(function(e){return Date.parse(e.t)>from});
 var h=document.createElement('div');
 if(fallback){
  var sel=document.createElement('select');
  [['24 hours',864e5],['3 days',3*864e5],['week',7*864e5]].forEach(function(o){
   var op=document.createElement('option');op.textContent='Show from: last '+o[0];op.value=o[1];sel.appendChild(op)});
  sel.addEventListener('change',function(){show(Date.now()-sel.value)});
  h.appendChild(sel);
 }
 list.appendChild(h);
 var ul=document.createElement('ul');
 items.slice(-5).reverse().forEach(function(e){var li=document.createElement('li');li.textContent=e.text;ul.appendChild(li)});
 list.appendChild(ul);
 if(items.length>5){var m=document.createElement('div');m.className='muted';m.textContent='+'+(items.length-5)+' more';list.appendChild(m)}
 if(!items.length&&fallback){var n=document.createElement('div');n.className='muted';n.textContent='Nothing new in this period.';list.appendChild(n)}
 box.hidden=!(items.length||fallback);list.hidden=box.hidden;
}
if(box)show(fallback?now-864e5:since);
var y=+get('y')||0;if(y)window.scrollTo(0,y);
setTimeout(function(){put('y',window.scrollY);location.reload()},15000);
})();
"""
