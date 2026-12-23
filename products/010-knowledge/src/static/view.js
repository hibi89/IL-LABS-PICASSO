import {paths} from "./icons.js";

export const $ = (id) => document.getElementById(id);
export const state = {profile:null, token:"", page:"", version:0, request:0, result:null, record:null};
export const roles = {reader:"열람자", editor:"작성자", approver:"승인자", operator:"운영자"};
export const events = {TRIP_END:"출장 종료",WORK:"근무",CLAIM:"청구",EVENT:"행사",ORDER:"구매 발주",HIRE:"입사"};
export const scopes = {HQ:"본사",BUSAN:"부산",ALL:"공통"};
export const reasons = {FOUND:"근거 확인",REVIEW:"확인 필요",CONFLICT:"상충",NONE:"근거 부족",INVALID:"입력 오류",SOURCE:"원문 탐색"};
export function getLabel(map,key){return Object.hasOwn(map,key)?map[key]:key}
export const locationOf = r => r.locator+" · "+r.file+" #"+r.record;
export const stamp = iso => (iso||"").slice(0,16).replace("T"," ");
export const fmt = n => Number(n).toLocaleString("ko-KR");
export const values = form => Object.fromEntries(new FormData(form));
export const localDate = () => new Date(Date.now()+32400000).toISOString().slice(0,10);
export const nonce = () => crypto.randomUUID();
class Template { constructor(value){this.value=value} }
const dictionary={"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;","\r":"&#13;"};
function safe(value){
  if(value instanceof Template)return value.value;
  if(Array.isArray(value))return value.map(safe).join("");
  if(value==null||value===false)return "";
  return String(value).replace(/[&<>"'\r]/g,m=>dictionary[m]);
}
export const h = (strings,...args)=>new Template(strings.reduce((s,part,i)=>s+(i?safe(args[i-1]):"")+part,""));
export function put(element, fragment) {
  if(typeof element==="string")element=$(element);
  if(element)element.innerHTML=safe(fragment);
}
export const icon = (name,size=16)=>h`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]||paths.file}"/></svg>`;
export const button = (action,label,graphic=null,style="",data="",disabled=false)=>h`<button type="button" class="btn ${style}" data-act="${action}" data-id="${data}" ${disabled?"disabled":""}>${graphic&&icon(graphic)}${label}</button>`;
export const small = (action,label,graphic,data="")=>h`<button class="square" type="button" data-act="${action}" data-id="${data}" aria-label="${label}" title="${label}">${icon(graphic,17)}</button>`;
export function option(value,label,chosen=false) {
  return h`<option value="${value}" ${chosen?"selected":""}>${label}</option>`;
}
export const list = (map,choice)=>Object.entries(map).map(([k,v])=>option(k,v,k===choice));
export const field = (label,name,type="text",value="",placeholder="",needed=true)=>h`<label class="field"><span>${label}</span><input type="${type}" name="${name}" value="${value}" placeholder="${placeholder}" autocomplete="off" ${needed?"required":""} ${type==="password"?h`maxlength="128"`:""}></label>`;
export const check = (name,label,needed=true)=>h`<label class="check"><input name="${name}" type="checkbox" ${needed?"required":""}>${label}</label>`;
export const box = (msg,warning=false)=>h`<div class="note ${warning?"caution":""}">${icon(warning?"warning":"info")}<div>${msg}</div></div>`;
export const empty = (title,descr,graphic="inbox")=>h`<div class="empty">${icon(graphic,26)}<strong>${title}</strong><p>${descr}</p></div>`;
export const heading = (title,descr,buttons="")=>h`<div class="heading"><div><h1>${title}</h1><p>${descr}</p></div><div class="actions">${buttons}</div></div>`;
export const submit = (label,graphic="check",style="primary")=>h`<button type="submit" class="btn ${style}">${icon(graphic)}${label}</button>`;
export const cancel = ()=>button("close","취소");
export const brand = ()=>h`<div class="brand"><img src="/static/il-prism.svg" width="34" height="34" alt=""><div><strong>IL LABS</strong><span>RuleLens</span></div></div>`;
export const tabs = (links,current,name)=>h`<div class="tabs" aria-label="${name}">${links.map(([id,title])=>h`<button type="button" aria-pressed="${String(id===current)}" data-act="tab" data-id="${id}">${title}</button>`)}</div>`;
export function notice(message,error=false) {
  clearTimeout(notice.timer);
  put("notice",h`<div class="toast ${error?"bad":""}" role="status">${icon(error?"warning":"done")}${message}</div>`);
  notice.timer=setTimeout(()=>put("notice",""),error?5800:2600);
}
export function close(){
  $("modal").close(); put("modal",""); state.dialog=null;
}
export function modal(title,body,style=""){
  const shell=$("modal");
  put(shell,h`<div class="dialog-head"><h2 id="dialog-title">${title}</h2>${small("close","닫기","x")}</div><div class="dialog-content">${body}</div><div id="modal-error" role="alert"></div>`);
  shell.className=style;
  state.dialog=title;
  if(!shell.open)shell.showModal();
  shell.scrollTop=0;
  const target=shell.querySelector("[autofocus]");
  if(target)target.focus();
}
export const pause = ms=>new Promise(resolve=>setTimeout(resolve,ms));
export const cancelled = Symbol("cancelled");
export function wipe(){
  close();
  clearTimeout(notice.timer);
  put("notice",""); put("app","");
  const number=state.version+1;
  for(const key of Object.keys(state))delete state[key];
  Object.assign(state,{version:number,token:"",page:"",request:0});
  document.getSelection()?.removeAllRanges();
}
export function logoutLocal(message){
  const active=state.token;
  wipe();
  document.dispatchEvent(new CustomEvent("locked",{detail:message}));
  if(active)fetch("/api/logout",{method:"POST",keepalive:true,cache:"no-store",
    headers:{"Content-Type":"application/json","X-RuleLens":"1","Authorization":"Bearer "+active},body:"{}"}).catch(()=>{});
}
export async function api(path,payload={},timeout=35000) {
  const version=state.version, headers={"Content-Type":"application/json","X-RuleLens":"1"};
  if(state.token)headers.Authorization="Bearer "+state.token;
  const controller=new AbortController(), alarm=setTimeout(()=>controller.abort(),timeout);
  let data,response;
  try{
    response=await fetch("/api/"+path,{method:"POST",cache:"no-store",redirect:"error",credentials:"omit",headers,
      body:JSON.stringify(payload),signal:controller.signal});
    data=await response.json();
  }catch{
    if(version!==state.version)throw cancelled;
    if(state.token){
      logoutLocal("연결이 끊겨 화면을 잠갔습니다. 로그인 후 최근 처리 이력을 확인하세요.");
      throw cancelled;
    }
    throw new Error("실행 중인 RuleLens에 연결할 수 없습니다. 프로그램을 다시 열어 주세요.");
  }finally{clearTimeout(alarm)}
  if(version!==state.version)throw cancelled;
  if(!response.ok){
    if(data.error==="EXPIRED"||data.error==="INTEGRITY"){
      logoutLocal(data.message);throw cancelled;
    }
    const error=new Error(data.message||"처리하지 못했습니다.");
    Object.assign(error,data);throw error;
  }
  return data;
}
export function report(error){
  if(error===cancelled)return;
  const message=error?.message||"작업을 다시 시도해 주세요.";
  const format=v=>Array.isArray(v)?v.join(", "):String(v);
  const content=h`${error.file?h`<b>${error.file} · 레코드 ${error.record}</b><br>`:""}${message}
    ${error.expected!=null?h`<p>기대 열　${format(error.expected)}</p><p>실제 열　${format(error.actual)}</p>`:""}`;
  const slot=$("modal").open?$("modal-error"):$("error");
  if(slot){put(slot,box(content,true));slot.scrollIntoView({block:"nearest"})}
  else notice(content,true);
}
export async function protect(element,fn) {
  const version=state.version;
  if(element?.dataset.busy)return;
  if(element){element.dataset.busy="1";element.setAttribute("aria-busy","true")}
  put("error","");put("modal-error","");
  try{await fn()}catch(err){if(state.version===version)report(err)}
  finally{if(element){delete element.dataset.busy;element.removeAttribute("aria-busy")}}
}
export async function fileBody(file){
  if(!file?.size||file.size>90*1024*1024)throw new Error("파일이 비었거나 읽기 한도를 넘습니다.");
  const version=state.version;
  return await new Promise((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>version===state.version?resolve(String(reader.result).split(",")[1]):reject(cancelled);
    reader.onerror=()=>reject(new Error("파일을 읽지 못했습니다."));
    reader.readAsDataURL(file);
  });
}
export function download(encoded, name){
  const raw=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
  const link=document.createElement("a");
  const url=URL.createObjectURL(new Blob([raw],{type:"application/octet-stream"}));
  link.href=url;link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(url),3000);
}
