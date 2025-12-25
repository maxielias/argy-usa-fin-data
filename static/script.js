async function fetchNews(page=1, per_page=12, category="") {
  const q = new URLSearchParams({ page, per_page });
  if (category) q.set("category", category);
  const res = await fetch(`/api/news?${q.toString()}`);
  return res.json();
}

function createCard(item) {
  const article = document.createElement("article");
  article.className = "card";

  const thumb = document.createElement("div");
  thumb.className = "thumb";
  const img = document.createElement("img");
  img.alt = item.headline || "";
  img.dataset.src = item.image || "/static/default-news.png";
  img.src = "/static/default-news.png";
  img.className = "lazy";
  thumb.appendChild(img);

  const body = document.createElement("div");
  body.className = "body";
  const titleHTML = document.createElement("h2");
  titleHTML.className = "title";
  const a = document.createElement("a");
  a.href = item.url || "#";
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  a.textContent = item.headline || "";
  titleHTML.appendChild(a);

  const meta = document.createElement("div");
  meta.className = "meta";
  meta.innerHTML = `<span class="source">${item.source || ''}</span><span class="date">${item._readable_date || ''}</span>`;

  const summary = document.createElement("p");
  summary.className = "summary";
  summary.textContent = item.summary || "";

  const cta = document.createElement("a");
  cta.className = "cta";
  cta.href = item.url || "#";
  cta.target = "_blank";
  cta.rel = "noopener noreferrer";
  cta.textContent = "Leer nota";

  body.appendChild(titleHTML);
  body.appendChild(meta);
  body.appendChild(summary);
  body.appendChild(cta);

  article.appendChild(thumb);
  article.appendChild(body);
  return article;
}

function renderNews(items) {
  const grid = document.getElementById("newsGrid");
  grid.innerHTML = "";
  if (!items || items.length === 0) {
    grid.innerHTML = "<p class='empty'>No hay noticias disponibles.</p>";
    return;
  }
  const frag = document.createDocumentFragment();
  items.forEach(it => frag.appendChild(createCard(it)));
  grid.appendChild(frag);
  initLazyLoad();
}

function renderPagination(total, page, per_page) {
  const nav = document.getElementById("pagination");
  nav.innerHTML = "";
  const totalPages = Math.max(1, Math.ceil(total / per_page));
  const makeBtn = (p, txt, disabled=false) => {
    const b = document.createElement("button");
    b.textContent = txt;
    b.disabled = disabled;
    b.className = "page-btn";
    b.addEventListener("click", () => loadAndRender(p));
    return b;
  };
  nav.appendChild(makeBtn(1, "Primera", page===1));
  nav.appendChild(makeBtn(Math.max(1,page-1), "«", page===1));
  const info = document.createElement("span");
  info.className = "page-indicator";
  info.textContent = ` ${page} / ${totalPages} `;
  nav.appendChild(info);
  nav.appendChild(makeBtn(Math.min(totalPages,page+1), "»", page===totalPages));
  nav.appendChild(makeBtn(totalPages, "Última", page===totalPages));
}

function populateCategorySelect(categories) {
  const sel = document.getElementById("categoryFilter");
  sel.innerHTML = `<option value="">Todas</option>`;
  categories.forEach(c => {
    const o = document.createElement("option");
    o.value = c;
    o.textContent = c;
    sel.appendChild(o);
  });
}

async function loadAndRender(page=1) {
  const per_page = parseInt(document.getElementById("perPage").value || "12", 10);
  const category = document.getElementById("categoryFilter").value || "";
  const data = await fetchNews(page, per_page, category);
  renderNews(data.items);
  renderPagination(data.total, data.page, data.per_page);
  if (!document.getElementById("categoryFilter").dataset.populated) {
    populateCategorySelect(data.categories || []);
    document.getElementById("categoryFilter").dataset.populated = "1";
  }
}

document.getElementById("perPage").addEventListener("change", () => loadAndRender(1));
document.getElementById("categoryFilter").addEventListener("change", () => loadAndRender(1));

// Lazy load images
function initLazyLoad() {
  const lazyImages = Array.from(document.querySelectorAll("img.lazy"));
  if ("IntersectionObserver" in window) {
    const obs = new IntersectionObserver((entries, observer) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          const img = entry.target;
          img.src = img.dataset.src || img.src;
          img.classList.remove("lazy");
          observer.unobserve(img);
        }
      });
    }, {rootMargin: "150px"});
    lazyImages.forEach(img => obs.observe(img));
  } else {
    lazyImages.forEach(img => { img.src = img.dataset.src || img.src; img.classList.remove("lazy"); });
  }
}

// inicio
loadAndRender(1);