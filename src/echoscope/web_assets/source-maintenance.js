let agendaBusy = false;
async function refreshAgenda(manual = false) {
  if (agendaBusy || !ui.token) return;
  agendaBusy = true; $("upcoming-refresh").disabled = true;
  try {
    const data = await api(manual ? "upcoming-refresh" : "upcoming", manual ? {} : undefined);
    $("upcoming-status").textContent = [data.detail, data.checked_at ? `Última consulta: ${detailTime.format(new Date(data.checked_at))}` : "Todavía no hay una consulta completada.", data.next_at ? `Próxima oportunidad de consulta: ${detailTime.format(new Date(data.next_at))}` : ""].filter(Boolean).join(" · ");
    $("upcoming-list").replaceChildren();
    for (const item of data.items) {
      const card = node("article", "upcoming-card");
      card.append(node("h3", "", item.title), node("p", "metadata", item.channel), dateClock(item.scheduled_at,"Inicio programado"));
      if (item.published_at) card.append(dateClock(item.published_at,"Anuncio publicado"));
      const overdue = new Date(item.scheduled_at).getTime() < Date.now();
      card.append(node("span",`source-age ${item.state === "live" ? "current" : overdue ? "warning" : ""}`, item.state === "live" ? "En vivo" : overdue ? "Hora prevista superada · confirmar estado" : "Programado"));
      card.append(node("p","metadata",item.terms.length ? `Coincidencias: ${item.terms.join(", ")}` : "Directo específico de tus fuentes"));
      const actions=node("div","input-row"); actions.append(originLink(item.url));
      const existing=ui.jobs.find(job=>job.resource_id===item.id || job.address===item.id || job.address===item.url);
      if(existing) actions.append(node("span","metadata","Ya está en tus fuentes"));
      else actions.append(button("Seguir este directo","button subtle",()=>showSource({name:item.title.slice(0,80),type_label:"Chat de un directo de YouTube",address:item.url,lifecycle:"transient",maintenance_days:7,tracking:"topic"})));
      card.append(actions);$("upcoming-list").append(card);
    }
    if(!data.items.length)$("upcoming-list").append(node("p","metadata","Sin directos programados en los resultados disponibles. Revisá el estado de consulta y Claves API."));
  } catch(error) { $("upcoming-status").textContent=error.message; }
  finally { agendaBusy=false;$("upcoming-refresh").disabled=false; }
}
$("upcoming-refresh").addEventListener("click",()=>refreshAgenda(true));
setInterval(()=>{if(ui.page === "sources")refreshAgenda();},30000);
$("source-type").addEventListener("change",()=>{
  if(!$("source-id").value)$("source-lifecycle").value=$("source-type").value === "Chat de un directo de YouTube" ? "transient" : "recurrent";
});
