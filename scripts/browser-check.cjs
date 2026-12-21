const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright-core');
const assert=require('node:assert/strict');
const fs=require('node:fs');
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROMIUM_BIN||undefined,headless:true,args:['--no-sandbox']});
 const errors=[];
 try {
  const page=await b.newPage({viewport:{width:1380,height:1000},deviceScaleFactor:1});
  page.on('pageerror', e=>errors.push(e.message));
  const url=process.env.PAGETRACE_URL||'http://127.0.0.1:8047';
  await page.goto(url);
  await page.getByRole('button',{name:/Aster Field Handbook/}).waitFor();
  await page.getByRole('button',{name:/How often/}).click();
  await page.locator('#result blockquote').filter({hasText:'every 14 days'}).waitFor();
  await page.screenshot({path:'docs/pagetrace-evidence.png',fullPage:true});
  await page.getByRole('button',{name:/Aster Field Handbook.pdf Page 2/}).click();
  assert.equal(await page.locator('#source-meta').innerText(),'PDF PAGE 2');
  await page.screenshot({path:'docs/pagetrace-source.png',fullPage:true});
  await page.getByRole('button',{name:'Close source'}).click();
  await page.getByRole('button',{name:/What belongs/}).click();
  await page.getByText(/Each inspection report includes the site code/).waitFor();
  await page.getByRole('button',{name:/Night Operations Guide/}).click();
  await page.getByRole('textbox',{name:'Question'}).fill('weather mast');
  await page.getByRole('button',{name:/Find evidence/}).click();
  await page.getByText(/No matching passage/).waitFor();
  await page.locator('#upload').setInputFiles({name:'Review Copy.pdf',mimeType:'application/pdf',buffer:fs.readFileSync('demo/Aster Field Handbook.pdf')});
  await page.getByRole('status').getByText(/Added Review Copy/).waitFor();
  await page.getByRole('button',{name:/Review Copy.pdf Page 2/}).waitFor();
  await page.locator('#upload').setInputFiles({name:'Broken.pdf',mimeType:'application/pdf',buffer:Buffer.from('invalid')});
  await page.getByRole('status').getByText(/valid \.pdf/).waitFor();
  const phone=await b.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
  await phone.goto(url);
  await phone.getByRole('button',{name:/How often/}).click();
  await phone.locator('#result blockquote').filter({hasText:'every 14 days'}).waitFor();
  assert.equal(await phone.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true);
  assert.deepEqual(errors,[]);
  console.log('Chromium: search → source page; scoped no-match; upload success/rejection; 390 px layout.');
 } finally {await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
