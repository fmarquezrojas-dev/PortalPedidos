import http from 'k6/http';
import {check, sleep, fail} from 'k6';
import {Trend} from 'k6/metrics';
const base = 'https://portal:8443';
const password = open('/run/seed-password').trim();
const paths = [
 ['clientes','/Orders/SearchCustomers?term=TC','TC0001'],
 ['productos','/Orders/SearchProducts?term=TP','TP0001'],
 ['catalogo','/Catalog','Productos y precios'],
 ['nuevo','/Orders/Create','create-order-form'],
 ['pedidos','/Orders','Mis pedidos'],
 ['directorio','/Customers','Directorio comercial']
];
const trends = paths.map(([name]) => new Trend('ms_'+name,true));
const smoke = __ENV.PROFILE === 'smoke';
export const options = {
 scenarios: { lectura: { executor:'per-vu-iterations', vus:smoke?1:3, iterations:smoke?3:25, maxDuration:'100s' } },
 noCookiesReset:true,
 thresholds: { checks:['rate==1'], http_req_failed:['rate<0.01'],
   ms_clientes:['p(95)<500'],ms_productos:['p(95)<500'],ms_catalogo:['p(95)<800'],
   ms_pedidos:['p(95)<800'],ms_directorio:['p(95)<800'] },
 summaryTrendStats:['avg','med','p(90)','p(95)','p(99)','max','count']
};
export default function(){
 if(__ITER===0){
   let f=http.get(base+'/Account/Login');
   const token=f.html().find('input[name="__RequestVerificationToken"]').first().attr('value');
   let login=http.post(base+'/Account/Login',{Email:'vendedor@portal.test',Password:password,RememberMe:'false',__RequestVerificationToken:token});
   if(!check(login,{'sesion autenticada':r=>r.status===200 && !r.url.includes('/Account/Login') && r.body.includes('/Account/Logout')})) fail('sesion');
 }
 for(let i=0;i<paths.length;i++){
   const [name,path,expected]=paths[i];
   const res=http.get(base+path,{redirects:0,timeout:'10s'});
   let ok=check(res,{[name]:r=>r.status===200 && r.body.includes(expected) && (i>1 || (r.json('items').length===20 && r.json('items.0.code')===expected))});
   if(ok) trends[i].add(res.timings.duration);
   sleep(0.10);
 }
}
export function handleSummary(data){
  const metrics={};
  for (const [k,v] of Object.entries(data.metrics)) {
    if(k.startsWith('ms_') || ['checks','http_req_failed','http_reqs','data_received','iterations'].includes(k)) metrics[k]=v.values;
  }
  return {stdout:'B2 '+JSON.stringify(metrics)+'\n'};
}
