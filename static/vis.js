async function fetchJson(url){
  const res = await fetch(url);
  if(!res.ok) throw new Error(await res.text());
  return res.json();
}

async function loadTickers(){
  const data = await fetchJson('/tickers');
  const sel = document.getElementById('ticker');
  sel.innerHTML = '';
  data.forEach(t=>{
    const opt = document.createElement('option'); opt.value = t; opt.textContent = t; sel.appendChild(opt);
  });
}

function buildChart(){
  const ctx = document.getElementById('chart').getContext('2d');
  return new Chart(ctx, {type:'line', data:{labels:[], datasets:[{label:'value', data:[], tension:0.2}]}, options:{scales:{x:{display:true}, y:{display:true}}}});
}

async function loadData(ticker, method, chart){
  const payload = await fetchJson(`/data/${ticker}/${method}?limit=200`);
  const items = payload.items || [];
  document.getElementById('raw').textContent = JSON.stringify(items.slice(0,200), null, 2);
  // try to extract timestamp and value
  const labels = items.map(it => it.timestamp || it.date || it.time || '');
  const values = items.map(it => it.value || it.close || it['Close'] || it['close'] || null);
  chart.data.labels = labels;
  chart.data.datasets[0].data = values;
  chart.update();
}

window.addEventListener('load', async ()=>{
  await loadTickers();
  const chart = buildChart();
  document.getElementById('refresh').addEventListener('click', async ()=>{
    const t = document.getElementById('ticker').value;
    const m = document.getElementById('method').value;
    try{
      await loadData(t,m,chart);
    }catch(err){
      alert('Error: '+err.message);
    }
  });
  // auto load first
  document.getElementById('refresh').click();
});
