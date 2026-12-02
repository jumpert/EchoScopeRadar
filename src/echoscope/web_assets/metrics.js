/* Local SVG charts: no external service receives monitoring data. */
const metricDefs = {
  timeline: ["Evolución de la actividad", "Publicaciones por día · UTC", "line"],
  tones: ["Cómo se expresa la gente", "Distribución del tono estimado", "donut"],
  sources: ["Medios más activos", "Publicaciones únicas por fuente", "bars"],
  words: ["Temas que más aparecen", "Publicaciones con cada palabra de la lista blanca", "dots"],
  resources: ["Recursos recientes", "Ordenados por su última captura", "ranking"],
  kinds: ["Dónde ocurre la conversación", "Distribución por tipo de contenido", "stacked"],
};
const metricLabels = {positive:"Positivo", negative:"Negativo", neutral:"Neutro", mixed:"Mixto"};
const metricPalette = ["var(--cyan)", "var(--violet)", "var(--orange)", "var(--green)", "var(--blue)", "var(--accent)"];
const metricNumber = new Intl.NumberFormat("es-UY");
const metricCards = new Map();
let metricsBusy = false;
function metricLabel(row) { return metricLabels[row.label] || names[row.label] || row.label || "Sin identificar"; }
function metricColor(row, index) {
  return ({positive:"var(--green)",negative:"var(--red)",neutral:"var(--blue)",mixed:"var(--violet)",NEWS_ARTICLE:"var(--cyan)",FEED_ENTRY:"var(--cyan)",LIVE_CHAT:"var(--violet)",COMMENT:"var(--orange)",PRESS_COMMENT:"var(--orange)",REVIEW:"var(--green)",YOUTUBE_VIDEO:"var(--red)",SOCIAL_COMMENT:"var(--blue)",FORUM_POST:"var(--accent)","Otras categorías":"var(--quiet)"})[row.label] || metricPalette[index % metricPalette.length];
}
function metricSvg(tag, attrs = {}, text = "") {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, String(value));
  if (text) el.textContent = text;
  return el;
}
function chartCanvas(label, width = 540, height = 250) {
  const svg = metricSvg("svg", {viewBox:`0 0 ${width} ${height}`, role:"img", "aria-label":label, class:"metric-svg"});
  svg.append(metricSvg("title", {}, label));
  return svg;
}
function metricTable(rows, total, key) {
  const table = node("table", "metric-table"), head = node("thead"), tr = node("tr");
  tr.append(node("th", "", key === "timeline" ? "Día UTC" : "Detalle"), node("th", "", "Publicaciones"));
  if (["tones","kinds"].includes(key)) tr.append(node("th", "", "% del total"));
  head.append(tr); table.append(head);
  const body = node("tbody");
  for (const row of rows) {
    const line = node("tr"); line.append(node("td", "", metricLabel(row)), node("td", "metric-numeric", metricNumber.format(row.value)));
    if (["tones","kinds"].includes(key)) line.append(node("td", "metric-numeric", `${(100 * row.value / Math.max(1,total)).toFixed(1)} %`));
    body.append(line);
  }
  table.append(body); return table;
}
function metricLegend(rows, total) {
  const list = node("ul", "metric-legend");
  rows.forEach((row, index) => {
    const line = node("li"), swatch = node("span", "metric-swatch"); swatch.style.background = metricColor(row,index);
    line.append(swatch, node("span", "", metricLabel(row)), node("strong", "", metricNumber.format(row.value)), node("span", "metric-percent", `${(100*row.value/total).toFixed(1)} %`));
    list.append(line);
  });
  return list;
}
function distributionChart(rows, total, mode) {
  const wrap = node("div", `metric-distribution ${mode}`);
  const svg = chartCanvas("Distribución de publicaciones; valores exactos en la leyenda", mode === "donut" ? 240 : 540, mode === "donut" ? 240 : 70);
  let offset = 0;
  rows.forEach((row, index) => {
    const share = row.value / total;
    const segment = mode === "donut"
      ? metricSvg("circle", {cx:120,cy:120,r:84,fill:"none",stroke:metricColor(row,index),"stroke-width":30,pathLength:100,"stroke-dasharray":`${share*100} ${100-share*100}`,"stroke-dashoffset":-offset*100,transform:"rotate(-90 120 120)"})
      : metricSvg("rect", {x:offset*540,y:12,width:share*540,height:38,fill:metricColor(row,index)});
    segment.setAttribute("tabindex","0");
    segment.append(metricSvg("title",{},`${metricLabel(row)}: ${row.value} (${(share*100).toFixed(1)} %)`));
    svg.append(segment); offset += share;
  });
  if (mode === "donut") {
    svg.append(metricSvg("text",{x:120,y:118,"text-anchor":"middle",class:"metric-donut-total"},metricNumber.format(total)),metricSvg("text",{x:120,y:142,"text-anchor":"middle",class:"metric-axis-label"},"publicaciones"));
  }
  wrap.append(svg, metricLegend(rows,total)); return wrap;
}
function lineChart(rows) {
  const svg = chartCanvas("Evolución diaria de publicaciones. Cada punto muestra el día y su valor.",540,250);
  const max = Math.max(1,...rows.map(row=>row.value)), ceiling = Math.max(2, Math.ceil(max/4)*4);
  const x = i => rows.length === 1 ? 290 : 52 + i*466/(rows.length-1), y = v => 198-v/ceiling*166;
  for(let i=0;i<=4;i++) {
    const v=ceiling*i/4;
    svg.append(metricSvg("line",{x1:52,x2:518,y1:y(v),y2:y(v),class:"metric-gridline"}),metricSvg("text",{x:42,y:y(v)+4,"text-anchor":"end",class:"metric-axis-label"},metricNumber.format(v)));
  }
  svg.append(metricSvg("text",{x:52,y:17,class:"metric-axis-label"},"Publicaciones"));
  const points=rows.map((row,i)=>`${x(i)},${y(row.value)}`).join(" ");
  svg.append(metricSvg("polyline",{points,fill:"none",stroke:"var(--cyan)","stroke-width":3,"stroke-linejoin":"round"}));
  rows.forEach((row,i)=>{
    const point=metricSvg("circle",{cx:x(i),cy:y(row.value),r:4,fill:"var(--cyan)",tabindex:0});
    point.append(metricSvg("title",{},`${row.label} UTC: ${row.value} publicaciones`)); svg.append(point);
    if(rows.length<=8 || i===0 || i===rows.length-1 || i % Math.ceil(rows.length/5) === 0) {
      svg.append(metricSvg("text",{x:x(i),y:222,"text-anchor":"middle",class:"metric-axis-label"},row.label.slice(5).split("-").reverse().join("/")));
    }
  });
  return svg;
}
function comparisonChart(rows, mode) {
  const list=node("ol",`metric-comparison ${mode}`), max=Math.max(1,...rows.map(row=>row.value));
  rows.forEach((row,index)=>{
    const item=node("li"), top=node("div","metric-comparison-label");
    top.append(node("span","metric-rank",String(index+1).padStart(2,"0")),node("span","",metricLabel(row)),node("strong","",metricNumber.format(row.value)));
    item.append(top);
    if(mode !== "ranking") {
      const track=node("div","metric-track"), mark=node("span",mode === "dots" ? "metric-dot" : "metric-bar");
      if(mode === "dots") mark.style.left=`${100*row.value/max}%`; else mark.style.width=`${100*row.value/max}%`;
      track.append(mark); item.append(track);
    }
    if(mode === "ranking" && row.last_at) item.append(dateClock(row.last_at,"Última captura"));
    list.append(item);
  });
  if(mode !== "ranking") {
    const scale=node("li","metric-comparison-scale");scale.append(node("span","","0"),node("span","",`${metricNumber.format(max)} publicaciones`));list.append(scale);
  }
  return list;
}
function renderMetric(key,state,data) {
  let rows=data[key], total=data.summary.total;
  const mode=state.mode.value;
  state.output.replaceChildren();
  state.context.textContent=`${state.query.days} días UTC · ${state.query.source ? `fuente: ${state.query.source}` : "todas las fuentes"} · ${metricNumber.format(total)} publicaciones en el período`;
  if(!total || !rows.length) {state.output.append(node("p","metric-empty","Sin datos para este período y filtro."));return;}
  if(["tones","kinds"].includes(key)) {
    const remainder=total-rows.reduce((sum,row)=>sum+row.value,0);
    if(remainder>0)rows=[...rows,{label:"Otras categorías",value:remainder}];
  }
  const graphic=mode === "table" ? metricTable(rows,total,key)
    : mode === "donut" || mode === "stacked" ? distributionChart(rows,total,mode)
    : mode === "line" ? lineChart(rows) : comparisonChart(rows,mode);
  state.output.append(graphic);
  if(mode !== "table") {
    const details=node("details","metric-data"), summary=node("summary","","Ver valores exactos");
    details.append(summary,metricTable(rows,total,key));state.output.append(details);
  }
  state.footer.textContent=`Actualizado ${detailTime.format(new Date())}${key === "words" ? " · Una publicación puede incluir varias palabras." : key === "timeline" ? ` · Últimos ${rows.length} días del período. Días sin capturas: 0; último día en curso.` : ""}`;
}
for(const [key,[title,description,recommended]] of Object.entries(metricDefs)) {
  const card=node("article",`metric-card metric-${key}`), header=node("div","metric-card-head"), titles=node("div");
  titles.append(node("h2","",title),node("p","metric-description",description));header.append(titles);
  const mode=node("select");mode.setAttribute("aria-label",`Gráfico de ${title}`);
  const options=key === "timeline" ? {line:"Línea",bars:"Barras",table:"Tabla"} : ["tones","kinds"].includes(key) ? {donut:"Dona",stacked:"Apilado",bars:"Barras",table:"Tabla"} : {ranking:"Ranking",dots:"Puntos",bars:"Barras",table:"Tabla"};
  for(const [value,label] of Object.entries(options)){const option=node("option","",label);option.value=value;mode.append(option);}
  let saved={};try{saved=JSON.parse(localStorage.getItem(`metric-${key}`)||"{}");}catch{}
  mode.value=saved.chartVersion===2 && Object.hasOwn(options,saved.mode) ? saved.mode : recommended;
  header.append(mode);
  const settings=node("details","metric-settings"), summary=node("summary","","Ajustar período y fuente"), form=node("form","metric-controls"),inputs={};
  for(const [field,label,value] of [["days","Últimos días (UTC)",7],["limit",key === "timeline" ? "Días en el gráfico" : "Cantidad de resultados",key === "timeline" ? 7 : 5],["source","Fuente (código)",""]]) {
    const wrap=node("label","",label),input=node("input");input.type=field === "source" ? "search" : "number";
    input.value=saved[field]??value;
    if(field !== "source"){input.min=1;input.max=field === "days" ? 3650 : 100;}
    else input.placeholder="Todas las fuentes";
    wrap.append(input);form.append(wrap);inputs[field]=input;
  }
  const apply=node("button","button subtle","Aplicar filtros");apply.type="submit";form.append(apply);settings.append(summary,form);
  const context=node("p","metric-context"), output=node("div","metric-output"),footer=node("p","metric-footer");
  card.append(header,context,settings,output,footer);$("metrics-grid").append(card);
  const state={inputs,mode,output,context,footer,query:Object.fromEntries(Object.entries(inputs).map(([k,v])=>[k,v.value])),data:null};metricCards.set(key,state);
  function save(){try{localStorage.setItem(`metric-${key}`,JSON.stringify({...state.query,mode:mode.value,chartVersion:2}));}catch{}}
  mode.addEventListener("change",()=>{save();if(state.data)renderMetric(key,state,state.data);});
  form.addEventListener("submit",event=>{event.preventDefault();state.query=Object.fromEntries(Object.entries(inputs).map(([k,v])=>[k,v.value]));save();refreshMetrics();});
}
async function refreshMetrics() {
  if(metricsBusy||!ui.token||ui.page !== "metrics")return;
  metricsBusy=true;
  const requestedCase=ui.caseId;
  // Reuse identical filters across cards, so the dashboard reads each scope once.
  const requests=new Map();
  function fetchScope(query){const params=new URLSearchParams(query).toString();if(!requests.has(params))requests.set(params,api(`metrics?${params}`));return requests.get(params);}
  try {
    await Promise.all([...metricCards].map(async([key,state])=>{
      try {const data=await fetchScope(state.query);if(ui.caseId!==requestedCase)return;state.data=data;renderMetric(key,state,data);}
      catch(error){state.output.replaceChildren(node("p","metric-empty",error.message));}
    }));
    try {
      const data=await fetchScope({days:7,limit:5,source:""});
      if(ui.caseId!==requestedCase)return;
      const summaries=[["Publicaciones únicas",metricNumber.format(data.summary.total)],["Fuentes con actividad",metricNumber.format(data.summary.sources)],["Última captura",data.summary.last_at ? detailTime.format(new Date(data.summary.last_at)) : "Sin capturas"]];
      $("metrics-summary").replaceChildren(...summaries.map(([label,value])=>{const item=node("div","metric-kpi");item.append(node("span","",label),node("strong","",value));return item;}));
    }catch(error){$("metrics-summary").textContent=error.message;}
  } finally {metricsBusy=false;}
}
setInterval(refreshMetrics,10000);

let metricLayout={mode:"rows3",order:Object.keys(metricDefs),widths:{},heights:{}};
try{const stored=JSON.parse(localStorage.getItem("metric-layout-v1")||"null");if(stored&&typeof stored==="object")metricLayout={...metricLayout,...stored};}catch{}
if(!["rows3","1","2","3"].includes(metricLayout.mode))metricLayout.mode="rows3";
if(!Array.isArray(metricLayout.order))metricLayout.order=[];
metricLayout.order=[...new Set([...metricLayout.order.filter(key=>Object.hasOwn(metricDefs,key)),...Object.keys(metricDefs)])];
if(!metricLayout.widths||typeof metricLayout.widths!=="object")metricLayout.widths={};
if(!metricLayout.heights||typeof metricLayout.heights!=="object")metricLayout.heights={};
let metricDrag=null,metricMaximized=null,metricScreen=false;
function saveMetricLayout(){try{localStorage.setItem("metric-layout-v1",JSON.stringify(metricLayout));}catch{}}
function applyMetricLayout(){
  const active=document.activeElement;
  const columns=metricLayout.mode==="rows3"?Math.ceil(metricLayout.order.length/3):Number(metricLayout.mode);
  $("metrics-grid").style.setProperty("--metric-columns",columns);
  $("metrics-layout").value=metricLayout.mode;
  for(const key of metricLayout.order){
    const card=document.querySelector(`.metric-${key}`),span=Math.min(columns,Math.max(1,Number(metricLayout.widths[key])||1));
    card.style.gridColumn=`span ${span}`;
    $("metrics-grid").append(card);
    const width=card.querySelector(".metric-width");width.value=String(span);
    if(metricLayout.heights[key])card.style.height=`${Math.max(260,Math.min(1600,Number(metricLayout.heights[key])||400))}px`;
  }
  saveMetricLayout();
  if(active?.isConnected)active.focus({preventScroll:true});
}
function moveMetric(key,direction){
  const index=metricLayout.order.indexOf(key),target=index+direction;
  if(target<0||target>=metricLayout.order.length)return;
  [metricLayout.order[index],metricLayout.order[target]]=[metricLayout.order[target],metricLayout.order[index]];applyMetricLayout();
}
function maximizeMetric(key){
  if(metricMaximized){document.querySelector(`.metric-${metricMaximized}`).classList.remove("metric-maximized");}
  metricMaximized=metricMaximized===key?null:key;
  for(const [id,state] of metricCards){
    const card=document.querySelector(`.metric-${id}`),expanded=id===metricMaximized;
    card.classList.toggle("metric-maximized",expanded);
    const control=card.querySelector(".metric-maximize");control.textContent=expanded?"Restaurar":"Ampliar cuadro";control.setAttribute("aria-expanded",String(expanded));
  }
}
async function setMetricScreen(enabled){
  metricScreen=enabled;$("metrics-page").classList.toggle("metrics-screen",enabled);
  $("metrics-screen").textContent=enabled?"Restaurar pantalla":"Ampliar pantalla";
  $("metrics-screen").setAttribute("aria-expanded",String(enabled));
  if(enabled&&!document.fullscreenElement){try{await document.documentElement.requestFullscreen?.();}catch{}}
  else if(!enabled&&document.fullscreenElement){await document.exitFullscreen().catch(()=>{});}
}
for(const key of Object.keys(metricDefs)){
  const card=document.querySelector(`.metric-${key}`),tools=node("div","metric-layout-tools"),title=metricDefs[key][0];
  card.dataset.metricKey=key;
  const handle=node("span","drag-handle","⠿");handle.draggable=true;handle.title=`Arrastrar ${title}`;
  handle.addEventListener("dragstart",event=>{metricDrag=key;event.dataTransfer.setData("text/plain",key);event.dataTransfer.effectAllowed="move";});
  handle.addEventListener("dragend",()=>{metricDrag=null;document.querySelectorAll(".metric-drop").forEach(el=>el.classList.remove("metric-drop"));});
  const before=button("←","button subtle",()=>moveMetric(key,-1),`Mover antes ${title}`),after=button("→","button subtle",()=>moveMetric(key,1),`Mover después ${title}`);
  const width=node("select","metric-width");width.setAttribute("aria-label",`Ancho de ${title}`);
  for(let n=1;n<=3;n++){const option=node("option","",`Ancho ${n}`);option.value=n;width.append(option);}
  width.addEventListener("change",()=>{metricLayout.widths[key]=Number(width.value);applyMetricLayout();});
  const reduce=button("Reducir","button subtle",()=>{metricLayout.widths[key]=1;delete metricLayout.heights[key];card.style.height="";applyMetricLayout();});
  const maximize=button("Ampliar cuadro","button subtle metric-maximize",()=>maximizeMetric(key));maximize.setAttribute("aria-expanded","false");
  tools.append(handle,before,after,width,reduce,maximize);card.querySelector(".metric-card-head").after(tools);
  card.addEventListener("dragover",event=>{if(metricDrag){event.preventDefault();card.classList.add("metric-drop");}});
  card.addEventListener("dragleave",event=>{if(!card.contains(event.relatedTarget))card.classList.remove("metric-drop");});
  card.addEventListener("drop",event=>{if(!metricDrag)return;event.preventDefault();const moving=metricDrag;metricDrag=null;card.classList.remove("metric-drop");if(moving!==key){metricLayout.order=metricLayout.order.filter(id=>id!==moving);metricLayout.order.splice(metricLayout.order.indexOf(key),0,moving);applyMetricLayout();}});
  card.addEventListener("pointerup",()=>{if(!card.classList.contains("metric-maximized")&&card.style.height){metricLayout.heights[key]=card.offsetHeight;saveMetricLayout();}});
}
$("metrics-layout").addEventListener("change",()=>{metricLayout.mode=$("metrics-layout").value;applyMetricLayout();});
$("metrics-screen").addEventListener("click",()=>setMetricScreen(!metricScreen));
$("metrics-reset").addEventListener("click",()=>{if(metricMaximized)maximizeMetric(metricMaximized);metricLayout={mode:"rows3",order:Object.keys(metricDefs),widths:{},heights:{}};document.querySelectorAll(".metric-card").forEach(card=>card.style.height="");applyMetricLayout();});
for(const tab of document.querySelectorAll("[data-page]"))tab.addEventListener("click",()=>{if(tab.dataset.page!=="metrics"){if(metricMaximized)maximizeMetric(metricMaximized);if(metricScreen)setMetricScreen(false);}});
document.addEventListener("keydown",event=>{if(event.key!=="Escape"||document.querySelector("dialog[open]"))return;if(metricMaximized){maximizeMetric(metricMaximized);event.preventDefault();}else if(metricScreen){setMetricScreen(false);event.preventDefault();}});
document.addEventListener("fullscreenchange",()=>{if(metricScreen&&!document.fullscreenElement)setMetricScreen(false);});
applyMetricLayout();
