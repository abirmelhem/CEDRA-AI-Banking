/** Application controller. No balance changes or ML inference take place here. */
import {api} from './api.js';
import {createViews} from './views.js';
import {esc,fmt,labelDate} from './format.js';
const $=id=>document.getElementById(id);
let state=null,MODEL=null,audit=[],busy=false,scanTimer=null,submissionId=null;
let mode=new URLSearchParams(location.search).get('mode')==='admin'?'admin':'customer';
let view='home',filter='All',query='',hideBalance=false;
const customerNav=[['home','⌂','Overview'],['cards','▣','My cards'],['transfer','↔','Transfers'],['transactions','≡','Transactions'],['insights','◔','Insights']];
const adminNav=[['home','⌂','Risk overview'],['transactions','≡','Transactions'],['alerts','⚑','Risk alerts'],['model','◉','AI model'],['audit','▤','Audit trail']];
const views=()=>createViews(state,MODEL,{mode,view,filter,query,hideBalance},audit);
const btn=(...args)=>views().btn(...args);
const txRows=(...args)=>views().txRows(...args);
const riskClass=(...args)=>views().riskClass(...args);
function nav(){
  document.body.classList.toggle('personal-mode',mode==='customer');
  const items=mode==='customer'?customerNav:adminNav;
  const content=items.map(([id,icon,name])=>'<button class="'+(view===id?'active':'')+'" data-nav="'+id+'"><i>'+icon+'</i>'+name+'</button>').join('');
  $('nav').innerHTML=content;$('mobileNav').innerHTML=content;
  $('customerSwitch').classList.toggle('active',mode==='customer');$('adminSwitch').classList.toggle('active',mode==='admin');
  $('crumb').textContent=mode==='customer'?'Personal banking':'Bank operations / AI risk';
  $('syncLabel').textContent=state?'Connected · local API':'Connecting…';
}
function render(){nav();if(state&&MODEL)$('content').innerHTML=views().render();}
function updateRows(){const x=$('tableBody');if(x){const v=views();x.innerHTML=v.tableRows(v.selectedRows());}}
function queryChanged(value){query=value;updateRows();}
function filterChanged(value){filter=value;updateRows();}
function setMode(m){if(!state)return;mode=m;view='home';filter='All';query='';closeModal();render();window.scrollTo({top:0,behavior:'smooth'});}
async function navigate(v){if(!state)return;if(mode==='customer'&&v==='transfer'){openTransfer();return;}view=v;filter='All';query='';if(view==='audit'){try{audit=await api.audit();}catch(e){toast(e.message);}}render();window.scrollTo({top:0,behavior:'smooth'});}
function toggleBalance(){hideBalance=!hideBalance;render();}
function updateState(next){if(!state||next.revision>=state.revision){state=next;render();}}
async function submitTx(kind){
  if(busy)return;
  const error=$('error'),amount=$('amount').value.trim(),name=$('name').value.trim(),currency=$('currency').value;
  if(!amount||!name){error.textContent='Enter a valid merchant and amount.';return;}
  const payload={request_id:submissionId,kind,name,amount,currency,new_device:!!$('newDevice')?.checked,
    foreign_location:!!$('foreign')?.checked,recent_attempts:Number($('velocity')?.value||0),late_night:!!$('night')?.checked};
  busy=true;const submit=$('modal').querySelector('[type=submit]');if(submit){submit.disabled=true;submit.textContent='Screening…';}
  try{const result=await api.submit(payload);updateState(result.state);closeModal();showScreening(result.transaction);}
  catch(e){if(error.isConnected)error.textContent=e.message;else toast(e.message);}
  finally{busy=false;if(submit?.isConnected){submit.disabled=false;submit.textContent='Submit payment';}}
}
async function review(id,approve){
  if(busy)return;busy=true;
  try{updateState(await api.review(id,approve?'approve':'reject'));closeModal();toast(approve?'Payment approved. Ledger updated.':'Payment rejected. Balance unchanged.');}
  catch(e){toast(e.message);}
  finally{busy=false;}
}
async function toggleFreeze(){
  if(busy)return;busy=true;
  try{updateState(await api.freeze(!state.frozen));toast(state.frozen?'Card frozen. Card payments are blocked.':'Card activated.');}
  catch(e){toast(e.message);}
  finally{busy=false;}
}
async function resetDemo(){
  if(busy||!confirm('Reset all simulated balances and transactions?'))return;busy=true;
  try{updateState(await api.reset());closeModal();toast('Demo restored.');}
  catch(e){toast(e.message);}finally{busy=false;}
}
let toastTimer;function toast(s){$('toast').textContent=s;$('toast').classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').classList.remove('show'),3700)}
function modal(title,subtitle,body){$('modal').innerHTML=`<div class="modalhead"><div><h2>${title}</h2><p>${subtitle}</p></div><button class="iconbtn" onclick="closeModal()" aria-label="Close">×</button></div>${body}`;$('overlay').classList.remove('hidden')}
function closeModal(){if(scanTimer!==null){clearTimeout(scanTimer);scanTimer=null}$('overlay').classList.add('hidden')}document.addEventListener('keydown',e=>{if(e.key==='Escape')closeModal()});
function openTransfer(){submissionId=crypto.randomUUID();modal('Send money','Transfer simulated funds to another CEDRA demo account.',`<form onsubmit="event.preventDefault();submitTx('transfer')"><div class="fields"><div class="field"><label>Recipient</label><select id="name"><option>Demo recipient · •• 8831</option></select></div><div class="fieldrow"><div class="field"><label>Amount</label><input id="amount" type="number" min=".01" step=".01" value="50" required></div><div class="field"><label>Currency</label><select id="currency"><option>USD</option><option>LBP</option></select></div></div><div class="security"><div class="security-mark">↔</div><div><b>Recipient's demo balance</b><span>${fmt(state.recipient.USD)} · ${fmt(state.recipient.LBP,'LBP')}</span></div></div><div class="message" id="error"></div></div><div class="modalfoot">${btn('Cancel','closeModal()','secondary')}<button class="btn" type="submit">Send transfer →</button></div></form>`.replace('class="btn secondary" onclick','type="button" class="btn secondary" onclick'))}
function openPayment(sim=false){submissionId=crypto.randomUUID();modal(sim?'Transaction simulator':'Virtual card payment','Test a normal or unusual payment with simulated funds.',`<div class="scenario"><button onclick="preset(false)">✓ Normal purchase</button><button class="risky" onclick="preset(true)">⚑ Suspicious scenario</button></div><form onsubmit="event.preventDefault();submitTx('card')"><div class="fields"><div class="field"><label>Merchant</label><input id="name" required maxlength="65" value="Coffee House"></div><div class="fieldrow"><div class="field"><label>Amount</label><input id="amount" type="number" min=".01" step=".01" value="12.50" required></div><div class="field"><label>Currency</label><select id="currency"><option>USD</option><option>LBP</option></select></div></div><div class="checks"><label><input type="checkbox" id="newDevice"> Unrecognized device</label><label><input type="checkbox" id="foreign"> Unusual location</label><label><input type="checkbox" id="night"> Late-night payment</label><div class="field"><label>Recent transaction attempts</label><input type="number" id="velocity" min="0" max="8" value="1"></div></div><div class="message" id="error"></div></div><div class="modalfoot"><button type="button" class="btn secondary" onclick="closeModal()">Cancel</button><button class="btn" type="submit">Screen & submit →</button></div></form>`)}
function preset(risky){$('name').value=risky?'International electronics store':'Coffee House';$('amount').value=risky?'180':'12.50';$('currency').value='USD';for(const id of ['newDevice','foreign','night'])$(id).checked=risky;$('velocity').value=risky?5:1}
function showScreening(t){let high=t.status==='Pending';modal('AI payment screening','Simulated transaction · '+t.id,`<div class="screening-stage"><div class="scan-disc"><div class="scan-outer"></div><div class="scan-inner">◈</div><span class="scan-sweep"></span></div><div class="screening-amount">${fmt(t.amount,t.currency)}</div><div class="scan-progress"><span></span></div><div class="scan-steps"><div>✓ &nbsp; Payment details processed</div><div>✓ &nbsp; Transaction pattern evaluated</div><div>✓ &nbsp; Model risk score generated</div></div></div><div class="modalfoot"><button class="btn secondary" onclick="finishScreening('${t.id}')">Show result now</button></div>`);scanTimer=setTimeout(()=>finishScreening(t.id),1750)}
function finishScreening(id){if(scanTimer!==null){clearTimeout(scanTimer);scanTimer=null}let t=state.transactions.find(x=>x.id===id);if(!t)return;toast(t.status==='Pending'?'AI flagged payment · funds held':'Payment completed · ledger updated');detail(id)}
function detail(id){let t=state.transactions.find(x=>x.id===id);if(!t)return;let risk=t.risk,rc=riskClass(risk);modal(esc(t.name),`${t.id} · ${labelDate(t.date)}`,`<div class="detail-summary"><div><div class="smalltxt">Amount</div><strong>${fmt(t.amount,t.currency)}</strong></div><span class="badge ${t.status.toLowerCase()}">${t.status}</span></div><div class="section-title">AI risk assessment <span class="badge ${rc}" style="margin-left:8px">${risk}% · ${rc.toUpperCase()}</span></div><div class="risk-dial" style="--val:${risk};background:conic-gradient(${t.flagged?'#ad3c41':risk>=Math.floor(MODEL.threshold*50)?'#b98138':'#317153'} ${risk}%,#edf1eb 0)"><strong>${risk}%</strong></div><div class="section-title">Risk factors · learned log-odds contributions</div>${t.reasons.length?t.reasons.map(r=>`<div class="reason"><div class="rbar" style="width:${Math.min(75,Math.abs(r.weight)*20)}px"></div><span>${esc(r.name)}</span><b style="margin-left:auto">${r.weight>=0?'+':''}${r.weight.toFixed(2)}</b></div>`).join(''):'<p class="smalltxt">No material risk factors.</p>'}<p class="smalltxt">${t.status==='Pending'?'Payment held for review. No funds have moved.':'Synthetic-data model score, not a confirmed fraud finding.'}</p>${mode==='admin'&&t.status==='Pending'?'<div class="modalfoot"><button class="btn danger" onclick="review(\''+t.id+'\',false)">Reject</button><button class="btn" onclick="review(\''+t.id+'\',true)">Approve payment</button></div>':'<div class="modalfoot"><button class="btn secondary" onclick="receipt(\''+t.id+'\')">Save receipt</button><button class="btn" onclick="closeModal()">Done</button></div>'}`)}
function notifications(){if(!state)return;let list=state.transactions.filter(t=>t.flagged);modal('Notifications','AI risk and payment activity.',txRows(list.length?list:state.transactions.slice(0,3)))}
function settings(){modal('Demo settings','This is a simulated banking environment.',`<div class="model-rows"><div>Data storage<b>Relational SQLite ledger</b></div><div>Payment network<b>None — simulated</b></div><div>Risk model<b>Server-side inference</b></div></div><div class="modalfoot"><button class="btn secondary" onclick="exportCSV()">Export ledger</button><button class="btn danger" onclick="resetDemo()">Reset demo</button></div>`)}
function download(name,content,mime){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([content],{type:mime}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}
function exportCSV(){const rows=[['ID','Date','Name','Amount','Currency','Category','Risk %','Status'],...state.transactions.map(t=>[t.id,t.date,t.name,t.amount,t.currency,t.category,t.risk,t.status])];download('CEDRA_transactions.csv',rows.map(r=>r.map(x=>'"'+String(x).replaceAll('"','""').replace(/^[=+@-]/,"'$&")+'"').join(',')).join('\n'),'text/csv')}
function receipt(id){let t=state.transactions.find(x=>x.id===id);if(t)download('CEDRA_'+id+'_receipt.txt',`CEDRA DIGITAL BANKING — SIMULATED RECEIPT\n${t.id}\n${t.date}\nRecipient: ${t.name}\nAmount: ${fmt(t.amount,t.currency)}\nStatus: ${t.status}\nAI Risk: ${t.risk}%\nNo real money involved.`,'text/plain')}
Object.assign(window,{setMode,navigate,queryChanged,filterChanged,toggleBalance,openTransfer,openPayment,preset,submitTx,finishScreening,detail,review,toggleFreeze,notifications,settings,resetDemo,closeModal,exportCSV,receipt});
document.addEventListener('click',event=>{const button=event.target.closest('[data-nav]');if(button)navigate(button.dataset.nav);});
async function init(){
  try{
    [state,MODEL]=await Promise.all([api.state(),api.models()]);render();
    setInterval(async()=>{if(busy||document.hidden)return;try{const latest=await api.state();if(latest.revision>state.revision){state=latest;if(view==='audit')audit=await api.audit();render();}}catch(e){$('syncLabel').textContent='API disconnected';}},1800);
  }catch(e){$('content').innerHTML='<div class="loading-state"><div><b>Cannot connect to CEDRA API</b><p>'+esc(e.message)+'</p><p>Run python run.py, then reload this page.</p></div></div>';}
}
init();
