"use strict";

let casePackage = null;
const casePackages = new Map();
let analysisDrafts = [];
let selectedDraft = null;

function caseOption(value, text) { const option = document.createElement("option"); option.value = value; option.textContent = text; return option; }
function caseStatus(c) { return ({running:"Operativo",paused:"Pausado",archived:"Archivado"})[c.state] || c.state; }

function renderCases() {
  $("case-workspace").hidden = !ui.externalDatabase;
  $("tab-reports").hidden = !ui.externalDatabase;
  if (!ui.externalDatabase) return;
  if (ui.caseId && !ui.cases.some(c => c.id === ui.caseId)) ui.caseId = null;
  const items = [{id:null,subject:"Vista general",state:"",captures:0}, ...ui.cases.filter(c => c.state !== "archived" || c.id === ui.caseId)];
  $("case-tabs").replaceChildren(...items.map(c => {
    const control = button(c.id ? `${c.subject} · ${c.captures} · ${caseStatus(c)}` : c.subject, "button subtle", () => selectCase(c.id));
    control.setAttribute("role","tab"); control.setAttribute("aria-selected",String(ui.caseId === c.id));
    return control;
  }));
  const current = ui.cases.find(c => c.id === ui.caseId);
  $("projection-case").textContent = current?.subject || "Vista general";
  $("case-current").textContent = current?.subject || "Vista general";
  $("case-context").textContent = current ? `${current.subject} · ${caseStatus(current)} · ${current.sources.length} fuentes` : "Hasta tres casos operativos. Cambiar de pestaña mantiene el monitoreo de los demás.";
  if(document.activeElement !== $("topic") || $("topic").dataset.caseId !== (ui.caseId || "")) $("topic").value = current ? current.rules.map(r => [r.phrase,...r.aliases].join(" | ")).join("\n") : "";
  $("topic").dataset.caseId = ui.caseId || "";
  $("topic").disabled = !current;
  $("topic-form").querySelector("button[type=submit]").disabled = !current;
  const selected = $("analysis-case").value;
  $("analysis-case").replaceChildren(...ui.cases.map(c => caseOption(c.id,`${c.subject} · ${caseStatus(c)}`)));
  $("analysis-case").value = selected || ui.caseId || ui.cases[0]?.id || "";
  const scope = $("report-case").value;
  $("report-case").replaceChildren(caseOption("","General: sección independiente por caso"),...ui.cases.map(c => caseOption(c.id,c.subject)));
  $("report-case").value = scope;
}

async function loadCases() {
  const result = await api("cases"); ui.cases = result.cases; renderCases();
}

async function selectCase(identifier) {
  ui.caseId = identifier; ++ui.sequence; ui.selectedAlerts.clear(); ui.frozen = false;
  renderCases(); $("panels").querySelectorAll(".stream-items").forEach(e => e.replaceChildren());
  $("report-case").value = identifier || "";
  dataView.query = null; dataView.rows = [];
  $("db-rows")?.replaceChildren();
  if (ui.page === "database") await loadData();
  await refresh(true);
  if (ui.page === "metrics") await refreshMetrics();
}

const caseDialog = document.createElement("dialog"); caseDialog.id = "case-dialog"; caseDialog.className = "case-dialog";
const caseHeading = node("h2","","Casos y listas blancas");
const closeCases = button("×","case-close",() => caseDialog.close()); closeCases.setAttribute("aria-label","Cerrar administración de casos"); closeCases.title="Cerrar";
const caseSelect = document.createElement("select"); caseSelect.id="case-manage-select";
const caseForm = document.createElement("form"); caseForm.className="source-form";
function caseField(label, field) { const wrap=node("label","",label);wrap.append(field);caseForm.append(wrap);return field; }
const caseSubject=caseField("Asunto",document.createElement("input"));caseSubject.required=true;caseSubject.maxLength=120;
const caseState=caseField("Estado",document.createElement("select"));caseState.append(caseOption("running","Operativo"),caseOption("paused","Pausado"),caseOption("archived","Archivado"));
const caseLines=caseField("Lista blanca · una frase por línea",document.createElement("textarea"));caseLines.rows=8;caseLines.placeholder="Ejército | ejersito\nCiberdefensa\nSeguridad informática";caseForm.append(node("p","case-hint","Separá las variantes de una frase con |. Cada caso conserva su propia lista y su historial."));
const caseSourceFields=document.createElement("fieldset");caseSourceFields.append(node("legend","","Fuentes compartidas"));caseForm.append(caseSourceFields);
const caseSave=document.createElement("button");caseSave.type="submit";caseSave.className="button primary";caseSave.textContent="Guardar caso y revisión de lista";caseForm.append(caseSave);
const caseFeedback=node("p");caseFeedback.setAttribute("role","status");
const historySelect=document.createElement("select");historySelect.id="case-revision";
const historyStart=document.createElement("input");historyStart.type="date";historyStart.setAttribute("aria-label","Reevaluar desde");
const historyEnd=document.createElement("input");historyEnd.type="date";historyEnd.setAttribute("aria-label","Reevaluar hasta");
const historyContent=node("pre","analysis-preview");
const viewCase=button("Ver caso seleccionado","button subtle",async()=>{if(caseSelect.value){caseDialog.close();await selectCase(caseSelect.value);}});
caseDialog.append(caseHeading,closeCases,caseSelect,viewCase,caseForm,caseFeedback,node("h3","","Historial y reevaluación a pedido"),historySelect,historyStart,historyEnd);
const recheck=button("Reevaluar período con esta revisión","button subtle",async()=>{
  try {
    if(!caseSelect.value || !historySelect.value || !historyStart.value || !historyEnd.value) throw new Error("Elegí caso, revisión y período.");
    const result=await api("cases/reevaluate",{case_id:caseSelect.value,revision:historySelect.value,start:historyStart.value,end:historyEnd.value},AbortSignal.timeout(180000));
    caseFeedback.textContent=`${result.evaluated} textos evaluados; la detección original se conserva.`;await loadCases();
  }catch(error){caseFeedback.textContent=error.message;}
});
const deleteCase=button("Eliminar caso e historial","button subtle",async()=>{
  const current=ui.cases.find(c=>c.id===caseSelect.value);if(!current)return;
  const confirmation=window.prompt(`Esta acción elimina las relaciones y el historial del caso ${current.subject}. Escribí ${current.id} para confirmar.`);
  if(confirmation!==current.id)return;
  try {await api("cases/delete",{case_id:current.id,confirmation});await loadCases();fillCaseEditor("");}
  catch(error){caseFeedback.textContent=error.message;}
});
caseDialog.append(recheck,historyContent,deleteCase);document.body.append(caseDialog);

async function fillCaseEditor(identifier) {
  caseSelect.replaceChildren(caseOption("","Nuevo caso"),...ui.cases.map(c=>caseOption(c.id,`${c.subject} · ${caseStatus(c)}`)));caseSelect.value=identifier;
  const current=ui.cases.find(c=>c.id===identifier);caseSubject.value=current?.subject||"";caseState.value=current?.state||"running";
  caseLines.value=current?.rules.map(r=>[r.phrase,...r.aliases].join(" | ")).join("\n")||"";
  caseSourceFields.replaceChildren(node("legend","","Fuentes compartidas"));
  const all=button("Seleccionar todas","button subtle",()=>{const checks=[...caseSourceFields.querySelectorAll("input[type=checkbox]")];const select=checks.some(c=>!c.checked);checks.forEach(c=>c.checked=select);all.textContent=select?"Deseleccionar todas":"Seleccionar todas";}); caseSourceFields.append(all);
  const sources=new Map(ui.jobs.map(j=>[j.source_id||j.id,j.name]));
  for(const [id,label] of sources){const check=document.createElement("input");check.type="checkbox";check.value=id;check.checked=current?.sources.includes(id)||false;const wrap=node("label","case-source");wrap.append(check,node("span","",label));caseSourceFields.append(wrap);}
  caseFeedback.textContent="";historySelect.replaceChildren();historyContent.textContent="";
  if(current){try{const data=await api("cases/history",{case_id:identifier});if(caseSelect.value!==identifier)return;historySelect.append(...data.revisions.map(r=>caseOption(r.id,`${r.created} · ${r.definition.length} términos · ${r.id.slice(0,8)}`)));historyContent.textContent=JSON.stringify(data,null,2);}catch(error){caseFeedback.textContent=error.message;}}
}
$("case-edit").addEventListener("click",async()=>{await loadCases();await fillCaseEditor(ui.caseId||"");caseDialog.showModal();});
caseSelect.addEventListener("change",()=>fillCaseEditor(caseSelect.value));
caseForm.addEventListener("submit",async event=>{
  event.preventDefault();caseSave.disabled=true;
  try {const data=await api("cases/save",{case_id:caseSelect.value||null,subject:caseSubject.value,state:caseState.value,lines:caseLines.value.split("\n"),sources:[...caseSourceFields.querySelectorAll("input:checked")].map(e=>e.value)});ui.cases=data.cases;ui.caseId=data.case_id;applyConfig(await api("bootstrap"));renderCases();await fillCaseEditor(data.case_id);caseFeedback.textContent="Caso guardado. Las revisiones anteriores permanecen en el historial.";await refresh(true);}
  catch(error){caseFeedback.textContent=error.message;}finally{caseSave.disabled=false;}
});

async function analysisTask(work) {try {$("analysis-status").textContent="Procesando…";await work();}catch(error){$("analysis-status").textContent=error.message;}}
function analysisPeriod(){return{case_id:$("analysis-case").value,start:$("analysis-start").value,end:$("analysis-end").value,timezone:$("analysis-zone").value};}
function showDraft(draft){selectedDraft=draft;$("analysis-response").value=JSON.stringify(draft.response,null,2);$("analysis-bundle").textContent=JSON.stringify(draft.bundle,null,2);renderSynthesis(draft);}
function renderSynthesis(draft){
  const container=$("analysis-review");container.replaceChildren(node("h2","","Revisar síntesis"));
  const controls=[];
  function sync(){const response={facts:[],inferences:[],limitations:[]};for(const item of controls){if(item.kind==="limitations")response.limitations.push(item.text.value);else response[item.kind].push({text:item.text.value,references:item.refs.value.split(",").map(s=>s.trim()).filter(Boolean)});}$("analysis-response").value=JSON.stringify(response,null,2);}
  for(const [kind,label] of [["facts","Hechos sustentados"],["inferences","Inferencias"],["limitations","Limitaciones"]]){
    container.append(node("h3","",label));
    for(const finding of draft.response[kind]||[]){const wrap=node("div","synthesis-finding");const text=document.createElement("textarea");text.rows=3;text.value=kind==="limitations"?finding:finding.text;text.readOnly=draft.status!=="draft";const entry={kind,text};const textLabel=node("label","","Texto");textLabel.append(text);wrap.append(textLabel);
      if(kind!=="limitations"){const refs=document.createElement("input");refs.value=finding.references.join(", ");refs.readOnly=text.readOnly;const label=node("label","","Evidencias que sustentan el hallazgo");label.append(refs);wrap.append(label);entry.refs=refs;refs.addEventListener("input",sync);}controls.push(entry);text.addEventListener("input",sync);container.append(wrap);
    }
  }
  $("analysis-approve").disabled=draft.status!=="draft";$("analysis-reject").disabled=draft.status!=="draft";
}
function usePackage(value){casePackage=value;$("analysis-download").disabled=!value;$("analysis-generate").disabled=!value;if(value)$("analysis-bundle").textContent=JSON.stringify(value.bundle,null,2);}
async function loadDrafts(){const data=await api("analysis/list",{case_id:$("analysis-case").value});analysisDrafts=data.drafts;$("analysis-drafts").replaceChildren(caseOption("","Seleccioná un borrador"),...analysisDrafts.map(d=>caseOption(d.id,`${d.created} · ${d.provider}/${d.model} · ${d.status}`)));}
$("analysis-period").addEventListener("submit",event=>{event.preventDefault();analysisTask(async()=>{casePackage=await api("analysis/bundle",analysisPeriod(),AbortSignal.timeout(90000));selectedDraft=null;$("analysis-bundle").textContent=JSON.stringify(casePackage.bundle,null,2);$("analysis-download").disabled=false;$("analysis-generate").disabled=false;$("analysis-status").textContent="Paquete preparado. Revisá los datos antes de enviarlos a IA.";await loadDrafts();});});
$("ai-config-form").addEventListener("submit",event=>{event.preventDefault();analysisTask(async()=>{const config={provider:$("ai-provider").value,model:$("ai-model").value,endpoint:$("ai-endpoint").value};await api("analysis/test",config,AbortSignal.timeout(120000));await api("analysis/config",config);$("analysis-status").textContent="Conexión probada y guardada.";});});
$("analysis-download").addEventListener("click",()=>{if(!casePackage)return;const url=URL.createObjectURL(new Blob([JSON.stringify(casePackage,null,2)],{type:"application/json"}));const link=node("a");link.href=url;link.download=`EchoScope-evidencia-${casePackage.bundle.case_id}.json`;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
const aiRunLabels={waiting:"Preparando envío",preparing:"Contexto guardado",sending:"Esperando respuesta del modelo",quota_exceeded:"Cuota o saldo insuficiente",switching:"Cambiando a la alternativa autorizada",saving:"Guardando respuesta validada",succeeded:"Borrador guardado",exhausted:"Alternativas agotadas; contexto conservado",failed:"Envío fallido; contexto conservado",interrupted:"Envío interrumpido"};
function showAIRun(record){
  $("analysis-conversation").textContent=JSON.stringify({proveedor:record.provider||null,modelo:record.model||null,consumo:record.usage||null,instrucciones:record.instructions||null,evidencia:record.bundle||null,respuesta:record.response||null},null,2);
  $("analysis-run-state").textContent=aiRunLabels[record.status]||record.status;
  $("analysis-run-events").replaceChildren(...record.events.map(e=>node("li","",`${new Date(e.at).toLocaleTimeString()} · ${e.provider||""} ${e.model||""} · ${aiRunLabels[e.status]||e.status}${e.detail?" · "+e.detail:""}`)));
}
async function pollAIRun(id){const record=await api("analysis/run-status",{run_id:id});showAIRun(record);return record;}
$("analysis-run-recover").addEventListener("click",()=>analysisTask(async()=>{const id=localStorage.getItem("echoscope-last-ai-run");if(!id)throw new Error("No hay un envío registrado en este navegador.");await pollAIRun(id);}));
$("analysis-connections").addEventListener("click",()=>analysisTask(async()=>{
  const data=await api("analysis/connections",{});
  $("analysis-alternatives").replaceChildren(...data.connections.map(c=>{const wrap=node("label","ai-alternative");const input=document.createElement("input");input.type="checkbox";input.value=c.id;wrap.append(input,node("span","",`${c.config.provider} / ${c.config.model} ${c.config.endpoint||"servicio oficial"}`));return wrap;}));
}));
$("analysis-generate").addEventListener("click",()=>analysisTask(async()=>{
  if(!casePackage)throw new Error("Prepará primero la evidencia.");
  const choices=[...$("analysis-alternatives").querySelectorAll("input:checked")];
  if(choices.length>3)throw new Error("Seleccioná hasta tres alternativas.");
  if(!window.confirm(`¿Enviar la evidencia al proveedor configurado y, si agota cuota, a estas alternativas? ${choices.map(e=>e.parentElement.textContent).join("; ")||"Ninguna"}. Puede consumir cuota o saldo de API.`))return;
  const packet=casePackage;const runId=crypto.randomUUID().replaceAll("-","");localStorage.setItem("echoscope-last-ai-run",runId);
  $("analysis-generate").disabled=true;$("analysis-progress").hidden=false;
  $("analysis-run-state").textContent="Iniciando envío…";
  const timer=setInterval(()=>pollAIRun(runId).catch(()=>{}),1500);
  try{
    const data=await api("analysis/generate",{id:packet.id,run_id:runId,confirm_send:true,alternatives:choices.map(e=>e.value)},AbortSignal.timeout(420000));
    showAIRun(data.run);
    if(data.id&&$("analysis-case").value===packet.bundle.case_id){await loadDrafts();showDraft(analysisDrafts.find(d=>d.id===data.id));$("analysis-drafts").value=data.id;}
    $("analysis-status").textContent=data.id?"Síntesis guardada. Revisala antes de aprobarla.":"No se obtuvo respuesta. El contexto y los intentos permanecen guardados.";
  }finally{clearInterval(timer);$("analysis-progress").hidden=true;$("analysis-generate").disabled=!casePackage;await pollAIRun(runId).catch(()=>{});}
}));
$("analysis-load").addEventListener("click",()=>analysisTask(async()=>{await loadDrafts();$("analysis-status").textContent="Borradores cargados.";}));
$("analysis-drafts").addEventListener("change",()=>{const draft=analysisDrafts.find(d=>d.id===$("analysis-drafts").value);if(draft)showDraft(draft);});
$("analysis-case").addEventListener("change",()=>{selectedDraft=null;$("analysis-response").value="";$("analysis-bundle").textContent="";usePackage(casePackages.get($("analysis-case").value)||null);loadDrafts().catch(error=>$("analysis-status").textContent=error.message);});
$("analysis-manual").addEventListener("click",()=>analysisTask(async()=>{if(!casePackage)throw new Error("Prepará un paquete antes de cargar la respuesta.");const data=await api("analysis/manual",{id:casePackage.id,response:JSON.parse($("analysis-response").value)});await loadDrafts();showDraft(analysisDrafts.find(d=>d.id===data.id));$("analysis-status").textContent="Respuesta validada como borrador. Falta tu revisión.";}));
for(const [id,approve] of [["analysis-approve",true],["analysis-reject",false]])$(id).addEventListener("click",()=>analysisTask(async()=>{if(!selectedDraft)throw new Error("Elegí un borrador.");const result=await api("analysis/review",{id:selectedDraft.id,response:JSON.parse($("analysis-response").value),approve});await loadDrafts();$("analysis-status").textContent=result.detail;}));
async function approvedForReport(){const all=[];for(const c of ui.cases){const data=await api("analysis/list",{case_id:c.id});all.push(...data.drafts.filter(d=>d.status==="approved").map(d=>({draft:d,subject:c.subject})));}$("report-approved").replaceChildren(...all.map(({draft,subject})=>caseOption(draft.id,`${subject} · ${draft.bundle.start} a ${draft.bundle.end} · ${draft.created}`)));}
$("analysis-report").addEventListener("click",()=>{$("report-start").value=$("analysis-start").value;$("report-end").value=$("analysis-end").value;$("report-case").value=$("analysis-case").value;$("open-report").click();});
$("open-report").addEventListener("click",()=>{if(ui.externalDatabase)approvedForReport().catch(error=>$("report-status").textContent=error.message);});
document.addEventListener("echoscope-bootstrap",()=>{renderCases();const today=new Date().toLocaleDateString("en-CA",{timeZone:"America/Montevideo"});$("analysis-start").value=today;$("analysis-end").value=today;});
$("analysis-all").addEventListener("click",()=>analysisTask(async()=>{const result=await api("analysis/bundle-general",analysisPeriod(),AbortSignal.timeout(180000));casePackages.clear();for(const packet of result.packages)casePackages.set(packet.bundle.case_id,packet);usePackage(casePackages.get($("analysis-case").value)||null);await loadDrafts();$("analysis-status").textContent="Paquetes preparados con un corte común. Elegí cada caso para generar y revisar su síntesis.";}));
for(const id of ["analysis-start","analysis-end","analysis-zone"])$(id).addEventListener("change",()=>{casePackages.clear();usePackage(null);selectedDraft=null;});
setInterval(()=>{if(ui.externalDatabase&&ui.token&&!caseDialog.open)loadCases().catch(()=>{});},15000);


$("ai-preset").addEventListener("change", event=>{
  const presets={
    gemini:{provider:"gemini",model:"gemini-2.5-flash-lite",endpoint:""},
    groq:{provider:"compatible",model:"openai/gpt-oss-20b",endpoint:"https://api.groq.com/openai/v1"},
    openrouter:{provider:"compatible",model:"openrouter/free",endpoint:"https://openrouter.ai/api/v1"},
    ollama:{provider:"ollama",model:"llama3.2",endpoint:"http://127.0.0.1:11434"},
  };
  const preset=presets[event.target.value]; if(!preset)return;
  $("ai-provider").value=preset.provider; $("ai-model").value=preset.model; $("ai-endpoint").value=preset.endpoint;
});
