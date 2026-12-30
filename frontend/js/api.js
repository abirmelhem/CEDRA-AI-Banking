export class ApiError extends Error {
  constructor(message,status){super(message);this.status=status;}
}
/** HTTP boundary: the server is the only authority for balances and fraud decisions. */
async function request(path,method='GET',body){
  const response=await fetch(path,{method,headers:{'Content-Type':'application/json'},cache:'no-store',
    ...(body===undefined?{}:{body:JSON.stringify(body)})});
  const data=await response.json().catch(()=>({detail:'Unexpected server response'}));
  if(!response.ok){
    const message=Array.isArray(data.detail)?data.detail.map(v=>v.msg).join('; '):data.detail;
    throw new ApiError(message||'The server rejected this action.',response.status);
  }
  return data;
}
export const api={
  state:()=>request('/api/state'),
  models:()=>request('/api/models'),
  audit:()=>request('/api/audit'),
  submit:payload=>request('/api/transactions','POST',payload),
  review:(id,decision)=>request('/api/transactions/'+encodeURIComponent(id)+'/review','POST',{decision}),
  freeze:frozen=>request('/api/card/freeze','POST',{frozen}),
  reset:()=>request('/api/reset','POST',{confirm:'RESET_DEMO'}),
};
