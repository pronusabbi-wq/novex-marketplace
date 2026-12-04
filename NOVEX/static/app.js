document.querySelectorAll('.search').forEach(form=>{
 const input=form.querySelector('input'), box=form.querySelector('.suggestions');
 if(!input||!box)return;
 const names=Array.from(document.querySelectorAll('.product-card h3')).map(x=>x.textContent.trim());
 input.addEventListener('input',()=>{
   const q=input.value.trim().toLowerCase(); box.innerHTML='';
   if(!q){box.classList.remove('show');return;}
   const matches=names.filter(n=>n.toLowerCase().includes(q)).slice(0,5);
   matches.forEach(n=>{const a=document.createElement('a');a.textContent=n;a.href='/shop?q='+encodeURIComponent(n);box.appendChild(a)});
   if(!matches.length){const a=document.createElement('a');a.textContent='Search all products for “'+input.value+'”';a.href='/shop?q='+encodeURIComponent(input.value);box.appendChild(a)}
   box.classList.add('show');
 });
 document.addEventListener('click',e=>{if(!form.contains(e.target))box.classList.remove('show')});
});
const observer=new IntersectionObserver(entries=>entries.forEach(e=>{if(e.isIntersecting){e.target.classList.add('visible');observer.unobserve(e.target)}}),{threshold:.08});
document.querySelectorAll('.product-card,.stat,.dash-tile,.promo').forEach(el=>{el.classList.add('reveal');observer.observe(el)});
