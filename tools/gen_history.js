// Ghi them gia tri hien tai cua data.js vao history.js (chuoi lich su cho trang chinh index.html).
// Chay: node tools/gen_history.js   (fetch_core.py goi sau khi ghi data.js).
// Chi them diem khi ngay cap nhat moi hon diem cuoi; cung ngay thi ghi de gia tri.
const fs=require('fs'),path=require('path');
const ROOT=path.join(__dirname,'..');
const F={vcb_ban:['fx','vcb_ban'],nhnn_tc:['fx','nhnn_tc'],tudo_ban:['fx','tg_tu_do_ban'],emp:['fx','spread_emp'],dxy:['dxy','value'],brent:['oil','brent'],gold:['gold','tg_usd'],on:['yield_curve','on'],ap_luc:['fx','ap_luc_tong_hop'],cny:['fx','usd_cny']};
function num(v){ if(typeof v==='number')return v; const s=String(v).trim();
  if(/den|đến|~|≈|\[|CAN|CẦN|uoc|ước/i.test(s))return null;
  const m=s.match(/^([+\-−]?)(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?/); if(!m)return null;
  let n=parseFloat(m[2].replace(/\./g,'')+(m[3]?'.'+m[3]:'')); if(m[1]==='-'||m[1]==='−')n=-n; return n;}
const iso=d=>{const [a,b,c]=d.split('/');return `${c}-${b}-${a}`;};
const D=new Function(fs.readFileSync(path.join(ROOT,'data.js'),'utf8')+';return D;')();
const hp=path.join(ROOT,'history.js');
const H=new Function(fs.readFileSync(hp,'utf8')+';return H;')();
let them=0;
for(const k in F){const [a,b]=F[k];const f=D[a]&&D[a][b];if(!f||f.value==null||!/^\d{2}\/\d{2}\/\d{4}$/.test(f.updated||''))continue;
  const n=num(f.value);if(n==null)continue;
  const src=String(f.source||'').replace(/\s+/g,' ').slice(0,60);
  if(k==='brent'&&!/EIA|datasets\/oil-prices/.test(src))continue; // chi giu gia giao ngay EIA (ke ca ban phat hanh lai datasets/oil-prices), khong tron gia ky han
  const d=iso(f.updated),arr=H[k]||(H[k]=[]),last=arr[arr.length-1];
  if(!last||last[0]<d){arr.push([d,n,src]);them++;}
  else if(last[0]===d&&last[1]!==n){last[1]=n;last[2]=src;them++;}}
const out='// Sinh boi tools/gen_history.js. Moi diem: [ngay ISO, gia tri, nguon].\nconst H = {\n'+
  Object.keys(H).map(k=>'  '+JSON.stringify(k)+': '+JSON.stringify(H[k])).join(',\n')+'\n};\n';
fs.writeFileSync(hp,out);
console.log('history.js: '+them+' diem moi/sua');
