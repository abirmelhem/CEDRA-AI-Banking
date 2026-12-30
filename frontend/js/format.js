export const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const fmt=(n,c='USD')=>c==='LBP'?Math.round(n).toLocaleString('en-US')+' LBP':new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'}).format(n);
export const labelDate=d=>new Date(d).toLocaleDateString('en-GB',{day:'numeric',month:'short'})+' · '+new Date(d).toLocaleTimeString('en-GB',{hour:'2-digit',minute:'2-digit'});
export const colorCats={'Groceries':'#37765d','Transport':'#92ad79','Education':'#c5aa73','Shopping':'#a6c2ad','Dining':'#738c7d','Other':'#cbd7cb','Transfer':'#769aa4'};
export const catIcon={'Groceries':'▤','Transport':'↗','Education':'▧','Shopping':'◇','Dining':'☕','Other':'···','Transfer':'↔','Income':'↓'};
