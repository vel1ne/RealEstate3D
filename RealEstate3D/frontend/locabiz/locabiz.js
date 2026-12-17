(() => {
  'use strict'
  const id = (name) => document.getElementById(name)
  const fmt = (value) => new Intl.NumberFormat('ru-RU').format(value)
  const icons = {
    bookmark:'<path d="M6 3.5h12v17l-6-4-6 4z"/>',
    brand:'<path d="M12 22S3.4 15 3.4 9.4a8.6 8.6 0 1 1 17.2 0C20.6 15 12 22 12 22Z"/><path d="m7.5 11 4-6 5 7-9-1Z"/><circle cx="7.5" cy="11" r="1.3"/><circle cx="11.5" cy="5" r="1.3"/><circle cx="16.5" cy="12" r="1.3"/>',
    pin:'<path d="M19.5 10c0 5-7.5 11-7.5 11S4.5 15 4.5 10a7.5 7.5 0 0 1 15 0Z"/><circle cx="12" cy="10" r="2.3"/>',
    compare:'<path d="M6 3v18M18 3v18M3 8h6m6 7h6"/>',user:'<circle cx="12" cy="8" r="3.5"/><path d="M4 21c.8-7 15.2-7 16 0"/>',
    menu:'<path d="M3 6h18M3 12h18M3 18h18"/>',sliders:'<path d="M3 6h5m4 0h9M3 12h11m4 0h3M3 18h3m4 0h11"/><circle cx="10" cy="6" r="2"/><circle cx="16" cy="12" r="2"/><circle cx="8" cy="18" r="2"/>',
    retail:'<path d="m3 10 2-6h14l2 6M4 11v9h16v-9M8 20v-6h4v6M3 10c0 3 4 3 4 0 0 3 5 3 5 0 0 3 5 3 5 0 0 3 4 3 4 0"/>',
    office:'<path d="M4 21h17M6 20V3h10v17m0-12h3v12M9 7h1m2 0h1M9 11h1m2 0h1M9 15h1"/>',
    warehouse:'<path d="m2 9 10-6 10 6v12H2Zm5 12V11h10v10M8 14h8m-8 3h8"/>',
    factory:'<path d="M3 21V9l6 3V7l6 4 1-8h3l2 18ZM7 16h1m3 0h1m3 0h1"/>',
    chip:'<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 3v3m6-3v3M9 18v3m6-3v3M3 9h3m-3 6h3m12-6h3m-3 6h3"/><path d="M10 10h4v4h-4z"/>',
    pulse:'<path d="M2 12h5l3-8 4 16 3-8h5"/>',cube:'<path d="m12 2 9 5v10l-9 5-9-5V7ZM3 7l9 5 9-5m-9 5v10"/>',
    archive:'<path d="m3 8 9-5 9 5ZM4 20h16M6 10v7m6-7v7m6-7v7"/>',next:'<path d="m9 5 7 7-7 7"/>',
    left:'<path d="m14 5-7 7 7 7"/>',right:'<path d="m10 5 7 7-7 7"/>'
  }
  const icon = (key) => '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">' + icons[key] + '</svg>'
  document.querySelectorAll('[data-icon]').forEach(node => node.replaceWith(document.createRange().createContextualFragment(icon(node.dataset.icon))))
  const categories = [
    {name:'Стрит-ритейл и общепит', icon:'retail', includes:'Магазины, кофейни, рестораны, ПВЗ, аптеки, салоны красоты.', fields:[['Пешеходный трафик','Высокий','Средний','Любой'],['Мощность электросети','от 15 кВт','от 30 кВт','от 60 кВт'],['Витринные окна','Обязательно','Желательно','Любые'],['Отдельный вход с первой линии','Да','Любой'],['Вытяжка для кухни','Любая','Отдельный канал']]},
    {name:'Офисы и коворкинги', icon:'office', includes:'Офисные блоки, коворкинги, переговорные, сервисные офисы.', fields:[['Класс БЦ','Любой','A','B'],['Планировка','Любая','Открытая','Кабинетная'],['До остановки','до 10 мин','до 5 мин'],['Парковка','Любая','На территории']]},
    {name:'Склады и логистика', icon:'warehouse', includes:'Склады, распределительные центры, дарксторы и терминалы.', fields:[['Подъезды для фур','от 1','от 2','от 4'],['Высота потолка','от 4 м','от 6 м','от 8 м'],['Погрузочный пандус','Обязательно','Любой'],['Температурный режим','Любой','Отапливаемый','Холодильный']]},
    {name:'Производство и цеха', icon:'factory', includes:'Мастерские, пищевые производства, сборочные и ремонтные цеха.', fields:[['Мощность электросети','от 30 кВт','от 60 кВт','от 100 кВт'],['Вентиляция','Приточно-вытяжная','Любая'],['Высота потолка','от 3 м','от 5 м'],['Подъезд грузовика','Да','Любой']]}
  ]
  const archive = window.LOCA_BIZ_OFFERS
  const rentals = archive.filter(offer => offer.deal === "rent" && offer.address && offer.filter_values.area_m2 > 0 && offer.filter_values.rent_month_rub > 0)
  const objects = [rentals.filter(offer => offer.property_type_slug === "retail").slice(0, 5), rentals.filter(offer => offer.property_type_slug === "office").slice(0, 1), rentals.filter(offer => offer.property_type_slug === "warehouse").slice(0, 1)].flat().map(offer => ({
    address: offer.address.replace(/^Саратовская область, Саратов, /, ""),
    district: offer.filter_values.district || "Не указан", area: offer.filter_values.area_m2, rent: offer.filter_values.rent_month_rub,
    href: "property-preview.html?" + new URLSearchParams({offer: offer.platform + ":" + offer.external_id})
  }))
  let featured
  const features = [
    ['pulse','Тепловые карты и динамика трафика','Найдите часы, когда у входа больше всего потенциальных клиентов.'],
    ['cube','3D-тур внутри помещения','Оцените планировку, колонны и состояние отделки онлайн.'],
    ['chip','AI-аналитика и Auto-SEO','Получите экспертный бизнес-обзор на основе 40+ ML-коэффициентов.'],
    ['archive','Паспорт и хронология арендаторов','Узнайте, кто работал в здании и что учесть для исторического фасада.']
  ]
  const districts = [
    ['пр-т Столыпина',2400,'Кофе навынос',860,303,146,'Для кофейни важно, на какой стороне улицы идут люди и заметен ли вход.', 'Центр'],
    ['ул. Московская',2100,'Пекарни, аптеки',740,358,97,'Сравните два соседних квартала: путь от остановки к офисам может проходить только по одной стороне.', 'Центр'],
    ['ул. Чапаева',1780,'Обеды, сервисы',610,174,128,'Проверьте спрос в обеденное окно и удобство короткой остановки для курьера.', 'Фрунзенский'],
    ['ул. Вольская',1660,'Салоны, ПВЗ',540,285,211,'Утренний и вечерний потоки различаются. Для кафе дополнительно изучите смену арендаторов, вытяжку и видимость входа.', 'Центр'],
    ['пр-т Энтузиастов',1080,'Дарксторы, склад',390,154,254,'Для склада критичны радиус разворота фуры, доступ к воротам и время выезда на магистраль.', 'Заводской']
  ]
  const layerNames = ['Пешеходный поток','Дефицит ниш','Здания с хронологией','Складские развязки']
  const buildingNames = ['Московская улица', 'Немецкая улица']
  let category = 0, feature = 0, period = 0, layer = 0, district = 0
  const savedProfiles = categories.map(c => c.fields.map(f => f[1]))
  const weekday = [12,24,50,95,65,49,57,68,55,48,52,72,100,75,46,26,14]
  const weekend = [7,11,21,36,53,65,81,94,85,69,66,75,80,72,51,35,18]
  const traffic = () => period ? weekend : weekday
  const toggle = (data, label, active, cls='', symbol='') => '<button type="button" class="'+cls+'" '+data+' aria-pressed="'+active+'">'+(symbol?icon(symbol):'')+label+'</button>'
  const row = (label,value) => '<div class="detailrow"><span>'+label+'</span><b>'+value+'</b></div>'

  function drawCategory() {
    id('categories').innerHTML = categories.map((c,i) => toggle('data-category="'+i+'"',c.name,category===i,'tab',c.icon)).join('')
    id('includes').textContent = categories[category].includes
    id('profiles').innerHTML = categories[category].fields.map(([label,...values],i) => '<label class="field"><span>'+label+'</span><select class="control" data-profile="'+i+'">'+values.map(v=>'<option'+(v===savedProfiles[category][i]?' selected':'')+'>'+v+'</option>').join('')+'</select></label>').join('')
  }
  function lineAtlas() {
    const lines = Array.from({length:25},(_,i)=>'<path d="M'+(40+i*6)+' -8 C'+(290+i*2)+' 38 '+(15+i*4)+' 96 '+(234+i*4)+' 169 S'+(320+i*9)+' 200 530 205" />').join('')
    return '<svg viewBox="0 0 490 215" preserveAspectRatio="xMidYMid slice" fill="none"><g stroke="#68a9ac" stroke-opacity=".46" stroke-width=".8">'+lines+'</g><g stroke="#6faaa6" stroke-dasharray="3 7" opacity=".5"><path d="M0 104h490M328 0v215"/></g><circle cx="328" cy="104" r="11" stroke="#75d1c1"/><circle cx="328" cy="104" r="3" fill="#91e5d5"/></svg><small>51.53° С. Ш. / 46.03° В. Д.</small>'
  }
  // The cutaway is projected from metre-based geometry. Turning the model changes the camera.
  const angles = {hero:0,feature:0,detail:0}
  function roomScene(key) {
    const angle = (34 + angles[key] * 12) * Math.PI / 180
    const c = Math.cos(angle), s = Math.sin(angle)
    const project = ([x,y,z]) => [(x-5)*c*29-(y-2.5)*s*29+224,(x-5)*s*12+(y-2.5)*c*12-z*24+129]
    const points = (pts) => pts.map(p=>project(p).map(n=>n.toFixed(1)).join(',')).join(' ')
    const faces = []
    function surface(pts,color,edge='none',width=.55) {
      const depth = pts.reduce((a,p)=>a+p[0]*s+p[1]*c+p[2]*.51,0)/pts.length
      faces.push({depth,svg:'<polygon points="'+points(pts)+'" fill="'+color+'" stroke="'+edge+'" stroke-width="'+width+'" stroke-linejoin="round"/>'})
    }
    function box(x,y,z,w,d,h,colors) {
      const a=[x,y,z+h],b=[x+w,y,z+h],e=[x+w,y+d,z+h],f=[x,y+d,z+h]
      surface([a,b,e,f],colors[0])
      surface([b,[x+w,y,z],[x+w,y+d,z],e],colors[1])
      surface([f,[x,y+d,z],[x+w,y+d,z],e],colors[2])
    }
    const wood=['#cf9970','#946248','#a87a54'], metal=['#c1d6d4','#617b7f','#84999b'], dark=['#546b69','#243b3d','#374e4d'], mint=['#88b7ac','#486f6d','#608e84']
    // Base and jointed limestone tiles are drawn before the furniture.
    box(-.2,-.2,-.23,10.4,5.4,.23,['#c1c5b8','#5c6969','#738381'])
    for(let x=0;x<10;x++) for(let y=0;y<5;y++) surface([[x,y,.014],[x+.986,y,.014],[x+.986,y+.984,.014],[x,y+.984,.014]],['#dbd6c2','#d3cdb8','#c6c6b4'][(x+2*y)%3])
    const floor = faces.splice(0).map(f=>f.svg).join('')
    // Two cut walls, tall divided windows, display shelving and a counter.
    box(-.12,-.12,0,10.24,.13,2.75,['#ede5d0','#9ea397','#b7bcac'])
    box(-.13,0,0,.13,5.1,2.75,['#e5ddc8','#a7afa3','#b4b9a8'])
    const walls = faces.splice(0).sort((a,b)=>a.depth-b.depth).map(f=>f.svg).join('')
    for(let i=0;i<5;i++) {
      const x=.25+i*1.87
      box(x,.025,.78,1.69,.09,1.52,dark)
      box(x+.065,.145,.85,1.55,.03,1.39,['#c2dfdf','#8caeaf','#9bc4c0'])
      box(x+.78,.19,.83,.056,.035,1.44,metal)
      box(x+.05,.19,1.82,1.57,.04,.045,metal)
      box(x-.04,.02,.72,1.76,.23,.08,wood)
    }
    for(let j=0;j<3;j++) box(.045,.25+j*1.35,.84,.06,1.08,1.4,['#e5d9c1','#8ea8a3','#9ab2aa'])
    box(.45,.5,0,3.36,.67,.9,wood);box(.4,.45,.91,3.48,.78,.13,['#f4ead1','#c6bdad','#d9d0bb'])
    box(.67,.52,1.05,.78,.46,.44,metal);box(.76,.65,1.45,.53,.29,.07,dark)
    for(let i=0;i<3;i++) box(1.83+i*.36,.73,1.05,.15,.16,.18,['#fbf0da','#b8b8a9','#d4d2c0'])
    box(1.3,1.7,0,2.5,.74,1.02,wood);box(1.24,1.64,1.02,2.62,.87,.1,['#e8dbc1','#b7b39d','#cfbda1'])
    for(let i=0;i<8;i++) box(1.4+i*.28,2.445,.12,.035,.025,.78,['#e1b18b','#b77f54','#bd8759'])
    function chair(x,y) {box(x,y,.26,.42,.43,.12,mint);box(x,y+.36,.36,.42,.07,.35,mint);box(x+.06,y+.07,0,.08,.08,.27,dark);box(x+.29,y+.28,0,.08,.08,.27,dark)}
    function table(x,y) {box(x+.4,y+.29,.01,.13,.13,.69,dark);box(x,y,.70,.98,.76,.10,wood);chair(x-.42,y+.02);chair(x+1.03,y+.15)}
    table(5.2,1.06);table(7.98,1.34);table(6.45,3.36);table(3.53,3.5)
    box(.32,3.4,0,1.6,.6,.48,mint);box(.28,3.91,.40,1.70,.13,.50,mint)
    function plant(x,y) {box(x,y,.02,.45,.44,.52,['#c89a79','#997458','#b78762']);for(let j=0;j<9;j++){const a=j*2.39, dx=Math.cos(a)*.42,dy=Math.sin(a)*.45;surface([[x+.22,y+.22,.46],[x+.22+dx*.55-.1,y+.22+dy*.6,.96],[x+.22+dx,y+.22+dy,1.17+(j%3)*.12],[x+.22+dx*.5+.1,y+.22+dy*.4,.93]],['#56876e','#79a484','#477661'][j%3])}}
    plant(8.98,3.74);plant(.38,2.53);plant(4.31,.38)
    const scene = floor + walls + faces.sort((a,b)=>a.depth-b.depth).map(f=>f.svg).join('')
    const grid = '<pattern id="grid-'+key+'" width="22" height="22" patternUnits="userSpaceOnUse"><path d="M22 0H0v22" stroke="#75a6ab" stroke-width=".7" fill="none" opacity=".19"/></pattern>'
    return '<div class="room-wrap"><span class="visual-tag">3D-макет</span><svg viewBox="0 0 455 233" role="img" aria-label="Объёмный разрез кофейни с окнами, барной стойкой, столиками и растениями"><defs>'+grid+'</defs><rect width="455" height="233" fill="url(#grid-'+key+')"/><ellipse cx="226" cy="157" rx="141" ry="26" fill="#09181d" opacity=".31"/>'+scene+'</svg><span class="legend3d">Макет планировки</span><div class="view-tools"><button class="viewopt" data-turn="'+key+'" data-step="-1" aria-label="Предыдущий ракурс">'+icon('left')+'</button><button class="viewopt" data-turn="'+key+'" data-step="1" aria-label="Следующий ракурс">'+icon('right')+'</button></div></div>'
  }

  function heatMap(mapLayer, chosen, key, interactive) {
    const svgId = 'map-' + key
    const grid = '<pattern id="'+svgId+'-blocks" width="49" height="33" patternUnits="userSpaceOnUse" patternTransform="rotate(-23)"><rect width="49" height="33" fill="#172839"/><path d="M0 0H49V33H0Z" fill="none" stroke="#58727c" stroke-width="1.6"/><path d="M0 15h49m-35-15v33m20-33v33" stroke="#38505f" stroke-width=".9"/><path d="M2 2h9v9H2zm16 16h12v12H18zm18-14h9v7h-9z" fill="#233c48"/></pattern>'
    const gradients = ['#29d8bf','#ffc26f'].map((color,i)=>'<radialGradient id="'+svgId+'-heat-'+i+'"><stop stop-color="'+color+'" stop-opacity=".92"/><stop offset=".42" stop-color="'+color+'" stop-opacity=".42"/><stop offset="1" stop-color="'+color+'" stop-opacity="0"/></radialGradient>').join('')
    const river = 'M457 -5C449 31 416 53 431 87S449 139 415 168 393 225 370 243 341 282 350 319H570V-5Z'
    const roads = ['M-8 230Q90 199 163 152T312 99L450 43','M29 318L133 235 233 181 417 103','M-10 78L89 105 172 137 272 203 357 274','M90 0L138 68 260 135 369 219','M253 0L279 61 348 114 466 151','M0 282L101 257 158 223 238 203 319 158 432 123']
    const streets = roads.map(d=>'<path d="'+d+'" stroke="#203747" stroke-width="5"/><path d="'+d+'" stroke="#789097" stroke-width="1.4"/>').join('')
    const heat = districts.map((r,i)=>{
      const [x,y] = r.slice(4,6)
      if(mapLayer===2)return i<3?'<path d="m'+x+' '+(y-25)+' 24 17 -6 22 -34 3 -9 -25z" fill="#f2b96844" stroke="#f2b968" stroke-dasharray="3 2"/>':''
      if(mapLayer===3)return i===3||i===4?'<g stroke="#73d6cf" fill="#28575e"><rect x="'+(x-25)+'" y="'+(y-19)+'" width="31" height="17"/><rect x="'+(x+10)+'" y="'+(y-9)+'" width="19" height="16"/></g>':''
      return '<ellipse cx="'+(x+(mapLayer?12:0))+'" cy="'+y+'" rx="'+(mapLayer?52:71)+'" ry="'+(mapLayer?35:44)+'" transform="rotate(-23 '+x+' '+y+')" fill="url(#'+svgId+'-heat-'+((i+(mapLayer?1:0))%2)+')"/>'
    }).join('')
    const selected = districts[chosen]
    const pins = districts.map((r,i)=>{
      const active = i===chosen
      const hit = interactive?' tabindex="0" role="button" data-district="'+i+'" aria-label="Выбрать улицу '+r[0]+'" style="cursor:pointer"':''
      return '<g'+hit+' transform="translate('+r[4]+' '+r[5]+')"><circle r="18" fill="transparent"/>'+(active?'<circle r="14" fill="#2dd4bf2b" stroke="#7cf5df" stroke-width="1"/>':'')+'<circle r="'+(active?5:3)+'" fill="'+(active?'#9cffe7':'#b5d4d5')+'" stroke="#173641"/><text x="7" y="-8" font-size="11" font-family="Inter,sans-serif" fill="#e3f4f2" paint-order="stroke" stroke="#152938" stroke-width="3">'+r[0].replace('Центр / ','')+'</text></g>'
    }).join('')
    const logistics = mapLayer===3?'<path d="M80 18L144 61 210 130 223 199 175 256 147 307" stroke="#63e2d1" stroke-width="3" fill="none" stroke-dasharray="6 5"/>':''
    return '<svg viewBox="0 0 540 310" role="'+(interactive?'group':'img')+'" aria-label="Схематическая карта Саратова. '+layerNames[mapLayer]+'. '+selected[0]+'" preserveAspectRatio="xMidYMid meet"><defs>'+grid+gradients+'</defs><rect width="540" height="310" rx="8" fill="url(#'+svgId+'-blocks)"/><g fill="none">'+streets+'</g><path d="'+river+'" fill="#19374a" stroke="#4a7380" stroke-width="2"/><path d="M491 0C476 41 440 62 459 103S463 146 443 167 425 213 396 244 377 284 371 312" stroke="#2c5266" stroke-width="1.4" fill="none"/>'+heat+logistics+'<text x="458" y="209" fill="#77a8b7" font-family="sans-serif" font-size="14" letter-spacing="4" transform="rotate(-60 458 209)">ВОЛГА</text>'+pins+'<g transform="translate(28 29)" fill="#c2d9db"><path d="m0 -9 4 13 -4 -2 -4 2Z"/><text y="17" text-anchor="middle" font-size="8">С</text></g></svg>'
  }
  function barChart() {
    const data = traffic()
    const graph = data.map((v,i)=>{
      const x = 28+i*14.2
      return '<rect x="'+x+'" y="'+(117-v*.86)+'" width="8.5" height="'+(v*.86)+'" rx="1.8" fill="'+(v>=90?'#0b8c7b':'#83b9b2')+'"><title>'+String(i+6).padStart(2,'0')+':00 · индекс '+v+'</title></rect>'
    }).join('')
    const grid = [0,50,100].map(n=>'<path d="M25 '+(117-n*.86)+'H272" stroke="#c6d6d9" stroke-dasharray="3 3"/><text x="0" y="'+(120-n*.86)+'">'+n+'</text>').join('')
    return '<svg viewBox="0 0 280 139" role="img" aria-label="Относительный индекс потока по часам. '+(period?'Пик выходного дня в 13:00':'Пики буднего дня в 09:00 и 18:00')+'"><g font-size="8" fill="#4f6573" font-family="monospace">'+grid+graph+'<text x="24" y="133">06:00</text><text x="97" y="133">11:00</text><text x="166" y="133">16:00</text><text x="237" y="133">21:00</text></g></svg>'
  }
  function radar() {
    const labels = ['Трафик','Спрос','Ставка','Доступ','Инженерия']
    const vals = period?[.83,.91,.63,.87,.72]:[.94,.85,.63,.89,.72]
    const point = (i,r) => [111+Math.cos(i*Math.PI*2/5-Math.PI/2)*r,75+Math.sin(i*Math.PI*2/5-Math.PI/2)*r]
    const poly = (r)=>labels.map((_,i)=>point(i,r).join(',')).join(' ')
    const grids = [12,24,36,48].map(r=>'<polygon points="'+poly(r)+'" fill="none" stroke="#b7cdd0"/>').join('')
    const axes = labels.map((_,i)=>'<path d="M111 75L'+point(i,48).join(' ')+'" stroke="#c7d9dc"/>').join('')
    const captions = labels.map((l,i)=>{const [x,y]=point(i,59);return '<text x="'+x+'" y="'+(y+3)+'" text-anchor="'+(['middle','start','start','end','end'][i])+'" font-size="9" fill="#3c5261">'+l+'</text>'}).join('')
    return '<svg viewBox="0 0 222 139" role="img" aria-label="Профиль модели по пяти критериям"><g>'+grids+axes+'<polygon points="'+vals.map((v,i)=>point(i,48*v).join(',')).join(' ')+'" fill="#33b9a855" stroke="#188879" stroke-width="2"/>'+captions+'</g></svg>'
  }
  function featuredKey(offer) { return offer.id ?? offer.platform + ":" + offer.external_id }
  function featuredState(offer) {
    try { return JSON.parse(localStorage.getItem("locabiz:preview:" + featuredKey(offer))) ?? {} } catch { return {} }
  }
  const featuredTypes = {
    office: "Офис", warehouse: "Склад", retail: "Торговое помещение",
    industrial: "Производственное помещение", production: "Производственное помещение",
    "food-service": "Общепит", flexible: "Помещение свободного назначения",
    garage: "Гараж", building: "Здание", hotel: "Гостиница", business: "Готовый бизнес",
  }
  function showFeatured(offer) {
    featured = offer
    const fields = offer.filter_values
    const price = fields.rent_month_rub
    id("featured-type").textContent = featuredTypes[offer.property_type_slug] ?? "Коммерческое помещение"
    id("featured-address").textContent = offer.address || offer.name
    id("featured-price").textContent = [
      Number.isFinite(fields.area_m2) ? fmt(fields.area_m2) + " м²" : "",
      Number.isFinite(price) ? fmt(price) + " ₽/мес." : "Цена не указана",
    ].filter(Boolean).join(" · ")
    const query = offer.id ? {id: offer.id, from: "catalog"} : {offer: featuredKey(offer)}
    id("featured-link").href = "property-preview.html?" + new URLSearchParams(query)
    id("featured-save").disabled = false
    id("featured-save").setAttribute("aria-pressed", String(Boolean(featuredState(offer).favorite)))
  }
  async function loadFeatured() {
    const all = await window.LocaBizCatalog.offers(archive).catch(() => archive)
    const candidates = all.filter(offer => (offer.deal ?? "rent") === "rent" && (offer.address || offer.name))
    if (candidates.length) showFeatured(candidates[Math.floor(Math.random() * candidates.length)])
  }
  function renderObject() { id("object-view").innerHTML = roomScene("hero") }
  // Both panels reuse one set of controls for pointer and keyboard navigation.
  function connectTabs(list, pane, selectedIndex) {
    list.setAttribute('role', 'tablist')
    pane.setAttribute('role', 'tabpanel')
    pane.tabIndex = 0
    Array.from(list.children).forEach((tab, index) => {
      const selected = index === selectedIndex
      tab.id = list.id + '-tab-' + index
      tab.setAttribute('role', 'tab')
      tab.setAttribute('aria-controls', pane.id)
      tab.setAttribute('aria-selected', String(selected))
      tab.removeAttribute('aria-pressed')
      tab.tabIndex = selected ? 0 : -1
      if (selected) pane.setAttribute('aria-labelledby', tab.id)
    })
  }

  document.addEventListener('keydown', event => {
    const tab = event.target.closest('[role="tab"]')
    if (!tab) return
    const tabs = Array.from(tab.parentElement.children)
    const index = tabs.indexOf(tab)
    const vertical = tab.parentElement.getAttribute('aria-orientation') === 'vertical'
    const next = {
      [vertical ? 'ArrowDown' : 'ArrowRight']: (index + 1) % tabs.length,
      [vertical ? 'ArrowUp' : 'ArrowLeft']: (index + tabs.length - 1) % tabs.length,
      Home: 0,
      End: tabs.length - 1
    }[event.key]
    if (next === undefined) return
    event.preventDefault()
    tabs[next].click()
  })

  function renderFeature() {
    id('feature-list').innerHTML=features.map(([symbol,label,desc],i)=>'<button type="button" class="feature" data-feature="'+i+'" aria-pressed="'+(i===feature)+'">'+icon(symbol)+'<span><strong>'+label+'</strong><small>'+desc+'</small></span>'+icon('next')+'</button>').join('')
    const pane=id('feature-pane')
    connectTabs(id('feature-list'), pane, feature)
    if(feature===0)pane.innerHTML='<h3>Локация на карте</h3><p>Посмотрите здание и соседние предложения на карте Саратова.</p><a class="lightlink" href="team-map.html">Открыть карту →</a>'
    if(feature===1)pane.innerHTML='<h3>3D-макет планировки</h3><div class="viewport" style="margin:12px 0">'+roomScene("feature")+'</div><p class="fine">Стрелки меняют ракурс.</p>'
    if(feature===2)pane.innerHTML='<h3>Анализ соответствия запросу</h3><p>После подбора карточка покажет баллы по каждому критерию и пояснит, что нужно уточнить.</p>'
    if(feature===3)pane.innerHTML='<h3>История предложений</h3><p>На карте можно выбрать здание и посмотреть, какие предложения по нему сохранились в архиве.</p><a class="lightlink" href="team-map.html">Открыть карту →</a>'
  }
  function tableMarkup() {
    return '<table><thead><tr><th scope="col">Улица</th><th scope="col">Район</th></tr></thead><tbody>'+districts.map((r,i)=>'<tr class="'+(district===i?'selected-row':'')+'"><td><button class="district-choice" data-district="'+i+'" aria-pressed="'+(district===i)+'">'+r[0]+'</button></td><td>'+r[7]+'</td></tr>').join('')+'</tbody></table>'
  }
  function renderDistrict() {
    id('layers').innerHTML=layerNames.map((l,i)=>toggle('data-layer="'+i+'"',l,layer===i,'layer')).join('')
    id('city-map').innerHTML=heatMap(layer,district,'directory',true)
    id('layer-legend').textContent=['Схема пешеходных потоков','Модельные зоны спроса','Здания с записями арендаторов','Грузовые маршруты и хабы'][layer]
    id('district-caption').textContent=districts[district][0] + ' · схема для навигации'
    id('district-table').innerHTML=tableMarkup()
  }
  const dialog=id('dialog'), content=id('dialog-content')
  function openDialog(title,html) {
    panel=''
    id('dialog-title').textContent=title
    content.innerHTML=html
    if(!dialog.open)dialog.showModal()
    dialog.scrollTop=0
  }
  const factsKey='locabiz-atlas-facts-v1'
  let memoryFacts=[]
  function getFacts() {
    try {
      const raw=localStorage.getItem(factsKey)
      if(raw) {const parsed=JSON.parse(raw); if(Array.isArray(parsed))return parsed.filter(v=>v && typeof v.text==='string' && [0,1].includes(v.building))}
    } catch {}
    return memoryFacts
  }
  const escapeHtml = (s) => s.replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
  const apiBase = document.querySelector('meta[name="locabiz-api"]')?.content ||
    `http://${location.hostname || 'localhost'}:8000`
  async function api(path, body) {
    const options = { signal: AbortSignal.timeout(8000) }
    if (body) Object.assign(options, {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)
    })
    const response = await fetch(new URL(path, apiBase), options)
    if (response.status === 404) return null
    if (!response.ok) throw new Error(`HTTP ${response.status}`)
    return response.json()
  }
  async function loadDialog(title, request, render, actions = '') {
    openDialog(title, '<p role="status" aria-live="polite">Загружаем данные…</p>')
    const loading = content.firstElementChild
    try {
      const data = await request()
      if (dialog.open && content.firstElementChild === loading) render(data)
    } catch {
      if (dialog.open && content.firstElementChild === loading) {
        openDialog(title, '<p class="notice" role="alert">Не удалось получить данные от сервера. Проверьте, что API доступен, и повторите попытку.</p>'+actions)
      }
    }
  }
  const filterLabels = {
    area_m2:'Площадь, м²', rent_month_rub:'Аренда, ₽/мес', district:'Район',
    pedestrian_traffic_level:'Пешеходный трафик', power_kw:'Мощность, кВт', display_windows:'Витрины',
    first_line_entrance:'Вход с первой линии', kitchen_exhaust:'Вытяжка', office_class:'Класс БЦ',
    office_layout:'Планировка', minutes_to_stop:'До остановки, мин', on_site_parking:'Парковка',
    truck_access_count:'Подъезды для фур', ceiling_height_m:'Высота потолка, м', loading_ramp:'Пандус',
    temperature_mode:'Температурный режим', ventilation:'Вентиляция', truck_access:'Грузовой подъезд',
    floor_load_t_m2:'Нагрузка на пол, т/м²', osm_id:'Идентификатор здания OSM'
  }
  const optionLabels = {
    separate:'Отдельный канал', open:'Открытая', cabinet:'Кабинетная', heated:'Отапливаемый',
    refrigerated:'Холодильный', supply_exhaust:'Приточно-вытяжная'
  }
  function displayValue(value, field) {
    if (value == null) return 'Нет данных'
    if (typeof value === 'boolean') return value ? 'Да' : 'Нет'
    if (field === 'pedestrian_traffic_level') return ['Низкий','Средний','Высокий'][value] || 'Нет данных'
    if (field === 'osm_id' && typeof value === 'number') return String(value)
    if (typeof value === 'number') return fmt(value)
    return escapeHtml(Object.hasOwn(optionLabels,value) ? optionLabels[value] : String(value))
  }
  const checkOperators = {gte:'от ', lte:'до ', eq:''}
  const checkVerdicts = {met:'Соответствует', unknown:'Нужно уточнить', below_target:'Ниже цели', above_target:'Выше цели', different:'Отличается'}
  const travelLabels = {
    minutes_to_center:'До центра, мин',
    minutes_to_arterial:'До магистрали, мин',
    minutes_to_city_exit:'До выезда из города, мин'
  }
  const formatScore = new Intl.NumberFormat('ru-RU', {maximumFractionDigits: 0}).format

  function ratingFactorRow(factor) {
    const {field, status, checks = [], earned, weight} = factor
    const [label, unit] = (filterLabels[field] || travelLabels[field] || field).split(', ')
    const value = input => displayValue(input, field) + (typeof input === 'number' && unit ? ' ' + unit : '')
    const lower = checks.find(check => check.operator === 'gte')
    const upper = checks.find(check => check.operator === 'lte')
    let requirement = checks.map(check => (checkOperators[check.operator] ?? '') + value(check.target)).join(', ')
    let actual = checks.find(check => check.actual != null)?.actual
    if (field === 'area_m2' && lower && upper) {
      requirement = displayValue(lower.target, field) + '–' + value(upper.target)
    } else if (Object.hasOwn(travelLabels, field) && !checks.length) {
      requirement = 'до ' + value(factor.full_points_through_minutes) + ' для полного балла'
      actual = factor.actual_minutes
    }
    const condition = [escapeHtml(label), requirement].filter(Boolean).join(' ')
    const points = fmt(earned) + ' из ' + fmt(weight)
    if (status === 'unknown' || actual == null) return row(condition + ' — нет данных', points)

    const failed = checks.find(check => ['below_target', 'above_target', 'different'].includes(check.status))
    const verdict = status === 'unmet' ? ' · ' + (failed ? checkVerdicts[failed.status].toLowerCase() : 'условие не выполнено') : ''
    return row(condition + ', фактически ' + value(actual) + verdict, points)
  }

  function ratingBreakdown(rating) {
    if (!rating) return ''
    const coverage = rating.coverage == null ? '' : row('Покрытие данных', formatScore(rating.coverage) + '%')
    if (!rating.factors?.length) return coverage
    return coverage + '<details><summary>Из чего сложилась оценка</summary>' +
      rating.factors.map(ratingFactorRow).join('') + '</details>'
  }

  const resultByProperty = new Map()
  function catalogCard(result) {
    resultByProperty.set(String(result.property.id), result)
    const property = result.property
    const checks = (result.criteria ?? []).map(({field, operator, target, actual, status, kind}) => {
      const label = filterLabels[field] || field
      const comparison = checkOperators[operator]
      const verdict = checkVerdicts[status]
      return row(`${escapeHtml(label)} · ${comparison}${displayValue(target,field)}${kind==='preference'?' (желательно)':''}`, `${displayValue(actual,field)} · ${verdict}`)
    }).join('')
    return '<article class="result"><h3>'+escapeHtml(property.name)+'</h3><p>'+escapeHtml(property.address)+'</p>'+
      (result.score == null ? '<p>Оценка недоступна</p>' : row('Соответствие запросу', formatScore(result.score) + '/100'))+
      ratingBreakdown(result.rating)+
      (result.needs_availability_check ? '<p class="notice">Доступность аренды требует проверки</p>' : '')+
      (checks ? '<details><summary>Проверка условий</summary>'+checks+'</details>' : '')+
      '<button type="button" class="text-action" data-catalog-property="'+escapeHtml(property.id)+'">Открыть карточку →</button></article>'
  }
  function showCatalogProperty(propertyId) {
    const target = new URL('property-preview.html', location.href)
    target.searchParams.set('id', propertyId)
    const result = resultByProperty.get(propertyId)
    if (result) {
      try { sessionStorage.setItem('locabiz:result:' + propertyId, JSON.stringify(result)) } catch {}
    }
    location.assign(target)
  }
  function showWarehouseLocations() {
    return loadDialog('Складские локации', () => api('/recommendations?limit=20'), data => {
      if (!data || data.data_status === 'not_loaded') return openDialog('Складские локации','<p>Оценки складских локаций ещё не загружены.</p>')
      const locations = data.features.map(({properties}) => {
        const label = properties.address || properties.name || `OSM ${properties.osm_id}`
        return '<article class="result"><h3>'+escapeHtml(label)+'</h3>'+row('Оценка расположения',fmt(properties.score)+'/100')+
          '<button type="button" class="text-action" data-building-card="'+escapeHtml(String(properties.osm_id))+'">История предложений →</button></article>'
      }).join('')
      openDialog('Складские локации', locations || '<p>В выгрузке нет складских локаций.</p>')
    })
  }
  function showBuildingCard(osmId) {
    return loadDialog('История предложений', () => api('/api/v1/buildings/'+encodeURIComponent(osmId)), card => {
      if (!card) return openDialog('История предложений','<p>В архиве нет карточки этого здания.</p>')
      const offers = card.offers.map(offer => '<article class="result">'+
        row('Дата наблюдения',displayValue(offer.observed_on || offer.source_period))+
        row(offer.deal==='rent' ? 'Аренда' : 'Продажа',offer.price_total_rub == null ? 'Нет данных' : fmt(offer.price_total_rub)+' ₽'+(offer.deal==='rent' ? '/мес' : ''))+
        row('Оценка предложения',offer.assessment?.score == null ? 'Нет оценки' : fmt(offer.assessment.score)+'/100')+'</article>').join('')
      openDialog(card.building.address || 'История предложений','<p>Архивные предложения по этому зданию.</p>'+offers)
    })
  }
  function openHistory(index) {
    const saved=getFacts().filter(f=>f.building===index)
    openDialog(buildingNames[index],'<p>Запишите факт о здании и источник сведений. В этом прототипе дополнения хранятся в вашем браузере.</p>'+(saved.length?'<h3>Ваши дополнения</h3><ul class="archived-facts">'+saved.map(x=>'<li>'+escapeHtml(x.text)+'</li>').join('')+'</ul>':'')+'<form id="fact-form" data-building="'+index+'"><label for="fact-text">Факт и источник</label><textarea id="fact-text" rows="3" minlength="5" maxlength="700" required></textarea><button class="primary">Добавить факт <span>+50</span></button></form><p id="fact-status" role="status"></p>')
  }
  const adminDistrict = () => districts[district][7]
  function openPanel(key) {
    if(key==='object')return location.assign(id('featured-link').href)
    if(key==='directory') {
      const [name,rate,niches,flow,,,description,area] = districts[district]
      return openDialog(name,'<p class="fine">Профиль улицы · '+area+'</p>'+'<p>'+description+'</p><button class="primary" data-use-district>Подобрать в этом районе →</button>')
    }
    if(key==='compare')return comparisonPanel()
    if(key==='account')return cabinet()
    if(key==='menu')return openDialog('Разделы платформы','<nav class="mobilelinks">'+[['search','Подбор по ML'],['districts','Справочник улиц'],['guides','Гайды по форматам'],['history','Хроника зданий'],['model','Как работает ML']].map(([anchor,title])=>'<a id="menu-'+anchor+'" href="#'+anchor+'" data-close>'+title+' →</a>').join('')+'</nav>')
  }
  async function matches(event) {
    event.preventDefault()
    const min=Number(id('area-min').value), max=Number(id('area-max').value)
    const rawBudget=id('budget').value.replace(/\s/g,'')
    if(max<min){id('area-max').setCustomValidity('Максимальная площадь должна быть не меньше минимальной.');id('area-max').reportValidity();return}
    if(!/^\d+$/.test(rawBudget)||!Number.isSafeInteger(Number(rawBudget))||Number(rawBudget)<=0){id('budget').setCustomValidity('Введите положительный бюджет в рублях.');id('budget').reportValidity();return}
    if (formStep === 1) {
      showStep(2)
      id('profiles').querySelector('select').focus()
      return
    }
    const query = currentQuery()
    const edit = '<button type="button" class="mini-action" data-edit-search>Изменить условия</button>'
    await loadDialog('Подбор помещений', async () => {
      const result = await api('/api/v1/locabiz/search', query)
      if (!result) throw new Error('Search unavailable')
      return result
    }, ({matches, needs_verification}) => {
      resultByProperty.clear()
      const confirmed = matches.length ? '<h3>Подходит ('+matches.length+')</h3>'+matches.map(catalogCard).join('') : ''
      const unconfirmed = needs_verification.length ? '<h3>Требует уточнения ('+needs_verification.length+')</h3>'+needs_verification.map(catalogCard).join('') : ''
      openDialog('Результаты подбора','<p>'+escapeHtml(queryCaption(query))+'</p>'+
        (confirmed+unconfirmed || '<p class="notice">В каталоге нет помещений по этим условиям.</p>')+
        '<div class="result-actions">'+edit+'<button type="button" class="primary" data-save-query>Сохранить этот поиск</button></div><p id="query-status" role="status"></p>')
    }, edit)
  }
  document.addEventListener('click',event=>{
    const target=event.target.closest('button,[data-district],[data-footer-category],[data-close]')
    if(!target)return
    const d=target.dataset
    if(d.category!==undefined||d.footerCategory!==undefined){category=Number(d.category??d.footerCategory);drawCategory();if(d.footerCategory!==undefined)showStep(1)}
    else if(d.feature!==undefined){feature=Number(d.feature);renderFeature()}
    else if(d.period!==undefined){period=Number(d.period);renderFeature()}
    else if(d.layer!==undefined){layer=Number(d.layer);renderDistrict()}
    else if(d.district!==undefined){district=Number(d.district);renderDistrict()}
    else if(d.turn){angles[d.turn]=(angles[d.turn]+Number(d.step)+2+5)%5-2;if(d.turn==='hero')renderObject();else if(d.turn==='feature')renderFeature();}
    else if(d.modal)openPanel(d.modal)
    else if(d.history!==undefined)openHistory(Number(d.history))
    else if(d.useDistrict!==undefined){id('district-filter').value=adminDistrict();dialog.close();showStep(1);id('search').scrollIntoView()}
    else if(d.close!==undefined)dialog.close()
    if(event.detail===0&&Object.keys(d).some(k=>['category','objectView','feature','period','layer','district','turn'].includes(k))){
      const attr=Object.keys(d)[0].replace(/[A-Z]/g,c=>'-'+c.toLowerCase())
      const region=d.district!==undefined?(target.classList.contains('district-choice')?id('district-table'):id('city-map')):document
      const direction = d.turn ? '[data-step="' + d.step + '"]' : ''
      region.querySelector('[data-'+attr+'="'+Object.values(d)[0]+'"]' + direction)?.focus({preventScroll:true})
    }
  })
  document.addEventListener('keydown',event=>{if((event.key==='Enter'||event.key===' ')&&event.target.matches('g[data-district]')){event.preventDefault();district=Number(event.target.dataset.district);renderDistrict();id('city-map').querySelector('[data-district="'+district+'"]').focus()}})
  id('match-form').addEventListener('input',()=>{id('area-max').setCustomValidity('');id('budget').setCustomValidity('')})
  id('profiles').addEventListener('change',e=>{savedProfiles[category][Number(e.target.dataset.profile)]=e.target.value})
  id('match-form').addEventListener('submit',matches)
  content.addEventListener('submit',event=>{
    if(event.target.id!=='fact-form')return
    event.preventDefault()
    const fact=id('fact-text').value.trim()
    if(fact.length<5){id('fact-status').textContent='Добавьте описание и источник.';return}
    const building=Number(event.target.dataset.building), facts=getFacts()
    if(facts.some(f=>f.building===building&&f.text===fact)){id('fact-status').textContent='Этот факт уже есть в вашем списке.';return}
    memoryFacts=[...facts,{building,text:fact}]
    let message='Факт сохранён в этом браузере. Начислено 50 баллов знатока.'
    try{localStorage.setItem(factsKey,JSON.stringify(memoryFacts))}catch{message='Факт добавлен на время просмотра. Начислено 50 баллов.'}
    openHistory(building);id('fact-status').textContent=message
  })

  const guides = [
    {tech:['Электрическая мощность от 15–30 кВт под состав оборудования.','Отдельная приточно-вытяжная вентиляция.','Потолки от 3 м, витрины и отдельный вход с первой линии.'], weights:[['Поток в часы пик',35],['Остановки и вузы',25],['Конкуренты в радиусе 300 м',25],['Видимость входа',15]], checks:['Уточните ограничения на вывеску и крепления к фасаду.','Для своего ассортимента проверьте требования к расстоянию до социальных объектов.']},
    {tech:['Сверьте планировку с числом рабочих мест и переговорных.','Уточните мощность, кондиционирование и режим доступа.','Проверьте интернет в помещении и доступность лифта.'],weights:[['Доступ к транспорту',35],['Планировка и класс БЦ',30],['Инфраструктура рядом',20],['Парковка',15]],checks:['Уточните назначение помещения и условия размещения указателей.','Отдельно согласуйте круглосуточный доступ и распределение эксплуатационных расходов.']},
    {tech:['Измерьте высоту до балок, ширину ворот и рабочую зону пандуса.','Проверьте подъезды для фур и разворот внутри участка.','Сверьте температурный режим и нагрузку на пол с типом товара.'],weights:[['Подъезды и развязки',40],['Ворота и погрузка',25],['Геометрия склада',20],['Стоимость эксплуатации',15]],checks:['Уточните часы разгрузки и право использовать двор.','Проверьте назначение объекта и возможность хранения конкретной категории товаров.']},
    {tech:['Сопоставьте выделенную мощность с пусковыми нагрузками станков.','Проверьте вытяжку, водоснабжение и маршруты сырья.','Измерьте высоту под подъёмное оборудование и ширину ворот.'],weights:[['Электрика и вентиляция',40],['Логистика сырья',25],['Площадь и высота',20],['Инженерный резерв',15]],checks:['До подписания аренды согласуйте виды работ, шум и размещение оборудования.','Уточните назначение площадки и порядок вывода вытяжки.']}
  ]
  const articles = [
    {type:'Разбор локации', title:'Почему на ул. Вольской высокая сменяемость кафе и кому подойдёт это место', intro:'Как проверить гипотезу о сменяемости по истории арендаторов и вечернему потоку.', parts:[['Прочитайте хронологию','Смена названия на фасаде может означать ребрендинг. Сопоставьте даты работы заведений, договоры и сведения от собственника, прежде чем делать вывод о причине закрытия.'],['Проверьте свою аудиторию','Начните с замера утреннего потока. Сделайте второй замер вечером на той же стороне улицы и посчитайте, сколько прохожих останавливаются у витрины.'],['Что спросить на осмотре','Для кофейни с кухней уточните мощность и маршрут вытяжки. Для формата навынос важнее видимость входа, место очереди и конверсия в покупку.']], action:'Посмотреть Вольскую на карте',street:3},
    {type:'Логистика', title:'Где открыть склад или даркстор в Ленинском и Заводском районах',intro:'Сравните стоимость доставки с экономией на аренде и проверьте ворота на маршруте.',parts:[['Начните с заказов','Нанесите свои адреса доставки на карту и оцените длину типового рейса. Для даркстора имеет значение время последнего километра, для оптового склада — доступ фур.'],['Посчитайте полную стоимость','К аренде добавьте коммунальные платежи, охрану, погрузку и пробег. Дополнительные 10 км на 20 рейсах в день дают 200 км ежедневного пробега.'],['Проверьте маршрут в поле','Запланируйте въезд в часы пик, измерьте высоту ворот и место для разворота. В гайде склада эти факторы вынесены в отдельные фильтры.']],action:'Открыть гайд для складов',guide:2},
    {type:'Обзор рынка',title:'Как сравнить пешеходный поток на улицах Саратова',intro:'Как проверить, стоит ли пешеходный поток доплаты за аренду.',parts:[['Сопоставьте пять улиц','Замерьте поток в одинаковое время на каждой улице и сравните результаты.'],['Переведите ставку в бюджет','Для помещения 50 м² разница в ставке 300 ₽/м² означает 15 000 ₽ в месяц. Сравните эту сумму с валовой прибылью от дополнительных покупателей.'],['Проверьте пики','Средний дневной поток скрывает часы простоя. Сравните будни с выходными и отдельно посмотрите интервал, когда бизнес будет открыт.']],action:'Изучить рейтинг улиц',street:0}
  ]
  let guideIndex=0, formStep=1, activeArticle=-1, panel=''
  let noticeTimer
  function feedback(text) {
    const status=id('feedback')
    status.textContent=text
    clearTimeout(noticeTimer)
    noticeTimer=setTimeout(()=>{status.textContent=''},3000)
  }
  const storageKey='locabiz-portal-workspace-v1'
  function readDesk() {
    let raw={}
    try{raw=JSON.parse(localStorage.getItem(storageKey)||'{}')||{}}catch{}
    const list=(xs,length,defaults=[])=>Array.isArray(xs)?[...new Set(xs.filter(n=>Number.isInteger(n)&&n>=0&&n<length))]:defaults
    return {favorites:raw.catalogVersion===2?list(raw.favorites,objects.length):[],compare:raw.catalogVersion===2?list(raw.compare,objects.length):[],catalogVersion:2,reading:list(raw.reading,articles.length),search:validQuery(raw.search)?raw.search:null}
  }
  function validQuery(q) {
    return q && Number.isInteger(q.category) && categories[q.category] && [q.min,q.max,q.budget].every(n=>Number.isSafeInteger(n)&&n>0) && q.min<=q.max && [...id('district-filter').options].some(o=>o.value===q.area) && Array.isArray(q.profile) && q.profile.length===categories[q.category].fields.length && categories[q.category].fields.every((field,i)=>field.slice(1).includes(q.profile[i]))
  }
  const desk=readDesk()
  function keepDesk() {
    try{localStorage.setItem(storageKey,JSON.stringify(desk));return true}catch{return false}
  }
  function listToggle(list,value) {
    const i=list.indexOf(value)
    if(i===-1)list.push(value)
    else list.splice(i,1)
  }
  function currentQuery() {
    return {category,min:Number(id('area-min').value),max:Number(id('area-max').value),budget:Number(id('budget').value.replace(/\s/g,'')),area:id('district-filter').value,profile:[...savedProfiles[category]]}
  }
  function queryCaption(q) {
    return categories[q.category].name+' · '+q.min+'–'+q.max+' м² · до '+fmt(q.budget)+' ₽/мес · '+q.area
  }
  function showStep(n) {
    formStep=n
    id('basics').hidden=n===2
    id('profile-step').hidden=n===1
    id('step-marker').textContent='Шаг '+n+' из 2'
    id('step-segment').classList.toggle('on',n===2)
    id('form-heading').textContent=n===1?'Какое помещение ищете?':'Что важно для вашей ниши?'
    id('submit-label').textContent=n===1?'Начать подбор и уточнить параметры':'Рассчитать и подобрать локации'
    id('next-note').textContent=n===1?'На следующем шаге — трафик, мощность, подъезды и вытяжка под вашу нишу.':'Результаты и условия поиска можно сохранить в кабинете.'
    if(n===2)id('filter-summary').textContent=queryCaption(currentQuery())
  }
  const budgetInput = id('budget')
  const budgetRange = id('budget-range')
  const defaultMaxBudget = Number(budgetRange.max)

  function syncBudgetRange() {
    const amount = Number(budgetInput.value.replace(/\s/g, ''))
    if (!Number.isSafeInteger(amount) || amount < 1) return
    budgetRange.max = Math.max(defaultMaxBudget, amount)
    budgetRange.value = amount
    budgetRange.setAttribute('aria-valuetext', fmt(amount) + ' рублей в месяц')
  }

  budgetRange.addEventListener('input', () => {
    const amount = Number(budgetRange.value)
    budgetInput.value = fmt(amount)
    budgetRange.setAttribute('aria-valuetext', fmt(amount) + ' рублей в месяц')
  })
  budgetInput.addEventListener('input', syncBudgetRange)
  syncBudgetRange()

  function resumeSearch() {
    const q=desk.search
    if(!q)return
    category=q.category
    savedProfiles[category]=[...q.profile]
    id('area-min').value=q.min;id('area-max').value=q.max
    budgetInput.value = fmt(q.budget)
    syncBudgetRange()
    id('district-filter').value=q.area
    drawCategory();showStep(2)
    if(dialog.open)dialog.close()
    id('match-form').scrollIntoView({block:'start'})
    id('profiles').querySelector('select').focus({preventScroll:true})
  }
  function refreshActions() {
    const cmp=document.querySelector('header [data-modal="compare"]')
    cmp.dataset.count=desk.compare.length
    cmp.lastChild.textContent='Сравнение ('+desk.compare.length+')'
    for(const [attr,list,positive,negative] of [['fav',desk.favorites,'Убрать из избранного','Сохранить помещение'],['reading',desk.reading,'Убрать из сохранённого','Сохранить статью'],['compareObject',desk.compare,'Убрать из сравнения','Добавить в сравнение']]){
      const selector=attr.replace(/[A-Z]/g,c=>'-'+c.toLowerCase())
      document.querySelectorAll('[data-'+selector+']').forEach(btn=>{
        const active=list.includes(Number(btn.dataset[attr])),label=active?positive:negative
        btn.setAttribute('aria-pressed',String(active));btn.title=label;btn.setAttribute('aria-label',label)
        if(btn.classList.contains('mini-action'))btn.textContent=label
      })
    }
    id('resume-strip').hidden=!desk.search
    if(desk.search)id('resume-label').textContent='Сохранённый поиск · '+queryCaption(desk.search)
  }
  function guideView() {
    const g=guides[guideIndex]
    id('guide-tabs').innerHTML=['Стрит-ритейл и общепит','Офисы','Склады','Производство'].map((name,i)=>toggle('data-guide="'+i+'"',name,guideIndex===i,'tab',categories[i].icon)).join('')
    connectTabs(id('guide-tabs'), id('guide-content'), guideIndex)
    const items=arr=>'<ul>'+arr.map(s=>'<li>'+s+'</li>').join('')+'</ul>'
    id('guide-content').innerHTML='<div><p class="eyebrow">На осмотре</p><h3>Технические требования</h3>'+items(g.tech)+'</div><div><p class="eyebrow">Скоринг</p><h3>Веса факторов ML</h3><div class="weights">'+g.weights.map(([k,v])=>'<div class="weight"><span>'+k+'</span><b>'+v+'%</b><i style="--weight:'+v+'%"></i></div>').join('')+'</div></div><div><p class="eyebrow">До договора</p><h3>Право и архитектура</h3>'+items(g.checks)+'</div>'
  }
  function journalView() {
    id('articles').innerHTML=articles.map((a,i)=>'<article class="article-card pearl"><p class="eyebrow">'+a.type+'</p><h4>'+a.title+'</h4><p>'+a.intro+'</p><div class="article-foot"><button class="text-action" data-article="'+i+'">Читать разбор →</button><button class="bookmark" data-reading="'+i+'" aria-label="Сохранить статью">'+icon('bookmark')+'</button></div></article>').join('')
  }
  function articleView(i) {
    const a=articles[i]
    activeArticle=i
    openDialog(a.title,'<p class="eyebrow">'+a.type+'</p>'+a.parts.map(([h,p])=>'<h3>'+h+'</h3><p>'+p+'</p>').join('')+'<div class="result-actions"><button class="primary" data-related>'+a.action+' →</button><button class="mini-action" data-reading="'+i+'">Сохранить статью</button></div>')
    refreshActions()
  }
  function objectActions(i) {
    return '<div class="result-actions"><button type="button" class="mini-action" data-fav="'+i+'">Сохранить помещение</button><button type="button" class="mini-action" data-compare-object="'+i+'">Добавить в сравнение</button></div>'
  }
  function addObjectActions(i) {
    content.insertAdjacentHTML('beforeend',objectActions(i))
    refreshActions()
  }
  function showObject(i) {
    const offer = objects[i]
    if (offer) location.assign(offer.href)
  }
  function comparisonPanel() {
    const ids=desk.compare
    const metrics=[['Район',o=>o.district],['Площадь',o=>o.area+' м²'],['Аренда в месяц',o=>fmt(o.rent)+' ₽'],['Ставка за м²',o=>fmt(Math.round(o.rent/o.area))+' ₽']]
    const table=ids.length?'<div class="table-scroll"><table><thead><tr><th>Показатель</th>'+ids.map(i=>'<th>'+objects[i].address+'</th>').join('')+'</tr></thead><tbody>'+metrics.map(([k,fn])=>'<tr><th>'+k+'</th>'+ids.map(i=>'<td class="numeric">'+fn(objects[i])+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>':'<p>Выберите помещения ниже, чтобы увидеть их показатели рядом.</p>'
    openDialog('Сравнение помещений ('+ids.length+')',table+'<h3>Состав сравнения</h3>'+objects.map((o,i)=>'<div class="account-item"><b>'+o.address+'</b><button class="mini-action" data-compare-object="'+i+'"></button></div>').join(''))
    panel='compare';refreshActions()
  }
  function cabinet() {
    const objectLinks=desk.favorites.map(i=>'<div class="account-item"><button class="text-action" data-detail="'+i+'">'+objects[i].address+' →</button><button class="mini-action" data-fav="'+i+'"></button></div>').join('')
    const articleLinks=desk.reading.map(i=>'<div class="account-item"><button class="text-action" data-article="'+i+'">'+articles[i].title+' →</button><button class="bookmark" data-reading="'+i+'">'+icon('bookmark')+'</button></div>').join('')
    const facts=getFacts()
    openDialog('Ваш кабинет','<p class="fine">Сохранено в этом браузере · вход без регистрации</p><h3>Последний сохранённый поиск</h3>'+(desk.search?'<p>'+queryCaption(desk.search)+'</p><div class="result-actions"><button class="mini-action" data-resume>Продолжить подбор →</button><button class="mini-action" data-remove-search>Убрать сохранённый поиск</button></div>':'<p>После расчёта нажмите «Сохранить этот поиск».</p>')+'<h3>Избранные помещения</h3>'+(objectLinks||'<p>Нажмите закладку в карточке понравившегося помещения.</p>')+'<h3>Читать позже</h3>'+(articleLinks||'<p>Сохранённые статьи журнала появятся здесь.</p>')+row('Баллы знатока',facts.length*50)+(facts.length?'<ul>'+facts.map(f=>'<li>'+escapeHtml(f.text)+'</li>').join('')+'</ul>':''))
    panel='account';refreshActions()
  }
  function useFormat(next) {
    category=next;drawCategory();showStep(1)
    id('search').scrollIntoView()
    id('categories').querySelector('[aria-pressed=true]').focus({preventScroll:true})
  }
  const hint=id('categories')
  function showHint(e) {
    const b=e.target.closest('[data-category]')
    if(b)id('includes').textContent=categories[Number(b.dataset.category)].includes
  }
  for(const eventName of ['pointerover','focusin'])hint.addEventListener(eventName,showHint)
  for(const eventName of ['pointerleave','focusout'])hint.addEventListener(eventName,()=>{id('includes').textContent=categories[category].includes})
  id('back-step').addEventListener('click',()=>{showStep(1);id('categories').querySelector('[aria-pressed=true]').focus()})
  id('use-guide').addEventListener('click',()=>useFormat(guideIndex))
  document.addEventListener('click',event=>{
    const el=event.target.closest('button,[data-logistics]')
    if(!el)return
    const d=el.dataset
    if(d.guide!==undefined){guideIndex=Number(d.guide);guideView();if(event.detail===0)id('guide-tabs').querySelector('[aria-selected=true]').focus()}
    else if(d.logistics!==undefined){guideIndex=2;guideView()}
    else if(d.article!==undefined)articleView(Number(d.article))
    else if(d.detail!==undefined)showObject(Number(d.detail))
    else if(d.catalogProperty!==undefined)showCatalogProperty(d.catalogProperty)
    else if(d.warehouseLocations!==undefined)showWarehouseLocations()
    else if(d.buildingCard!==undefined)showBuildingCard(d.buildingCard)
    else if(d.related!==undefined){const a=articles[activeArticle];dialog.close();if(a.guide!==undefined){guideIndex=a.guide;guideView();id('guides').scrollIntoView()}else{district=a.street;layer=0;renderDistrict();id('districts').scrollIntoView()}}
    else if(d.editSearch!==undefined){dialog.close();showStep(1);id('match-form').scrollIntoView()}
    else if(d.resume!==undefined)resumeSearch()
    else if(d.removeSearch!==undefined){desk.search=null;keepDesk();cabinet()}
    else if(d.saveQuery!==undefined){
      desk.search=currentQuery();const persisted=keepDesk();refreshActions()
      id('query-status').textContent=persisted?'Поиск сохранён. Вы сможете продолжить с этого шага в кабинете.':'Поиск сохранён на время открытой страницы.'
    }
    else {
      const key=d.fav!==undefined?'favorites':d.reading!==undefined?'reading':d.compareObject!==undefined?'compare':null
      if(!key)return
      const n=Number(d.fav??d.reading??d.compareObject)
      listToggle(desk[key],n);const saved=keepDesk()
      const message=desk[key].includes(n)?(key==='compare'?'Помещение добавлено в сравнение.':'Сохранено в вашем кабинете.'):'Удалено из списка.'
      feedback(saved?message:message+' Доступно в этой вкладке.')
      if(dialog.open&&panel==='compare')comparisonPanel()
      else if(dialog.open&&panel==='account')cabinet()
      else refreshActions()
    }
  })
  guideView();journalView();refreshActions()
  if ('IntersectionObserver' in window) {
    const links=[...document.querySelectorAll('.nav a')]
    const watch=new IntersectionObserver(entries=>{
      const visible=entries.find(e=>e.isIntersecting)
      if(visible)links.forEach(a=>{
        if(a.hash==='#'+visible.target.id)a.setAttribute('aria-current','location')
        else a.removeAttribute('aria-current')
      })
    },{rootMargin:'-8% 0px -64% 0px'})
    links.forEach(a=>watch.observe(document.querySelector(a.hash)))
  }

  id('atlas-art').innerHTML=lineAtlas()
  const archiveCounts = [
    [archive.length, "предложений в архиве", "listings.html"],
    [archive.filter(offer => offer.deal === "rent").length, "объявлений об аренде", "listings.html"],
    [archive.filter(offer => offer.deal === "sale").length, "объявлений о продаже", "listings.html"],
    [new Set(archive.map(offer => offer.osm_id).filter(Boolean)).size, "зданий с объявлениями", "team-map.html"]
  ]
  id("archive-counts").innerHTML = archiveCounts.map(([count, label, href]) => `<a href="${href}"><strong>${fmt(count)}</strong><span>${label}</span></a>`).join("")
  drawCategory()
  renderObject()
  id("featured-save").addEventListener("click", () => {
    if (!featured) return
    const state = featuredState(featured)
    state.favorite = !state.favorite
    try {
      localStorage.setItem("locabiz:preview:" + featuredKey(featured), JSON.stringify(state))
      id("featured-save").setAttribute("aria-pressed", String(state.favorite))
    } catch { id("featured-save").title = "Не удалось сохранить помещение" }
  })
  loadFeatured()
  renderFeature()
  renderDistrict()
})()
