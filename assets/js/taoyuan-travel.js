(() => {
  "use strict";
  const cards=[...document.querySelectorAll(".tour-card")], filters=[...document.querySelectorAll("[data-filter]")];
  const search=document.querySelector("#tour-search"), result=document.querySelector("#tour-result");
  let chosen="all";
  function apply(){
    const q=(search.value||"").trim().toLocaleLowerCase(); let count=0;
    for(const c of cards){
      const visible=(chosen==="all"||c.dataset.categories.split(" ").includes(chosen))&&(!q||c.textContent.toLocaleLowerCase().includes(q));
      c.hidden=!visible;if(visible)count++;
    }
    result.textContent=count+" 筆旅遊推薦 · "+count+" places";
  }
  for(const b of filters)b.addEventListener("click",()=>{chosen=b.dataset.filter;filters.forEach(x=>x.setAttribute("aria-pressed",String(x===b)));apply();});
  search.addEventListener("input",apply);
  const frame=document.querySelector("#tour-map-frame"), label=document.querySelector("#tour-map-label"), link=document.querySelector("#tour-map-open");
  const mapButtons=[...document.querySelectorAll("[data-map]")];
  mapButtons.forEach(b=>b.addEventListener("click",()=>{
    const q=encodeURIComponent(b.dataset.map);
    label.textContent=b.dataset.label;
    frame.src="https://maps.google.com/maps?q="+q+"&output=embed";
    frame.title=b.dataset.label+" Google 地圖";
    link.href="https://www.google.com/maps/search/?api=1&query="+q;
    mapButtons.filter(x=>x.classList.contains("tour-map-place")).forEach(x=>x.setAttribute("aria-pressed",String(x.dataset.map===b.dataset.map)));
    if(!b.classList.contains("tour-map-place"))document.querySelector("#travel-map").scrollIntoView({behavior:"smooth",block:"start"});
  }));
})();
