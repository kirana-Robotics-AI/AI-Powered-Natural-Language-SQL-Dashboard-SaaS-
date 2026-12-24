import {readFile} from 'node:fs/promises'
import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'

const browser=await chromium.launch({channel:'msedge',headless:true})
try{
 const page=await browser.newPage()
 page.setDefaultTimeout(7000)
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 const click=name=>page.getByRole('button',{name,exact:true}).click()
 const visible=text=>page.getByText(text,{exact:true}).first().waitFor()
 await page.goto('http://127.0.0.1:'+Number(process.argv[2]))
 await click('New here? Create an account')
 await page.getByLabel('Username').fill('sandbox')
 await page.getByLabel('Password').fill('temporary-testing')
 await click('Create workspace')
 await visible('Bring your first dataset into the workspace')
 await click('Import CSV files')
 await visible('Drop CSV files here')
 const csv=(name,text)=>({name,mimeType:'text/csv',buffer:Buffer.from(text)})
 await page.locator('input[accept=".csv"]').setInputFiles([
   csv('orders.csv','id,price\n001,9\n002,100\n003,\n'),
   csv('items.csv','id,qty\n001,2\n002,1\n')])
 await click('Import & process 2 files')
 await visible('What stands out in orders')
 await click('SQL editor')
 await page.getByLabel('SQL',{exact:true}).fill('SELECT SUM(price * qty) AS amount FROM orders JOIN items USING(id)')
 await click('Run query')
 await visible('118')
 await click('Dashboard')
 await visible('91.67%')
 await page.getByLabel('Compare by').selectOption('columns')
 await page.getByLabel('Dashboard dataset').selectOption('items')
 await visible('100%')
 await click('Manage datasets')
 await page.getByRole('row').filter({hasText:'orders'}).getByText('Rename').click()
 await page.getByLabel('Rename orders').fill('Monthly Orders.csv')
 await click('Save name')
 await visible('Renamed orders to monthly_orders.')
 await page.reload()
 await page.getByRole('button',{name:'monthly_orders',exact:true}).first().click()
 await visible('What stands out in monthly_orders')
 await click('Import data')
 const sources={
   orders:'order_id,customer_id,order_status,order_purchase_timestamp,order_approved_at,order_delivered_carrier_date,order_delivered_customer_date,order_estimated_delivery_date\na,c,delivered,2026-02-01,,,,',
   customers:'customer_id,customer_unique_id,customer_state,customer_city\nc,001,SP,test',
   order_items:'order_id,order_item_id,product_id,seller_id,shipping_limit_date,price,freight_value\na,1,p,s,2026-02-02,20,5',
   products:'product_id,product_category_name\np,books',
   order_reviews:'order_id,review_score\na,4'
 }
 await page.locator('input[accept=".csv"]').setInputFiles(
   Object.entries(sources).map(([name,data])=>csv('olist_'+name+'_dataset.csv',data+'\n')))
 await click('Import & process 5 files')
 await visible('What stands out in olist_processed')
 await click('SQL editor')
 await page.getByLabel('Question',{exact:true}).fill('How many columns are in the processed dataset?')
 await click('Generate SQL')
 await click('Run query')
 await visible('21')
 await click('Dashboard')
 await visible('Average order value')
 await visible('25')
 await page.getByLabel('Group sales by').selectOption('customer_state')
 await visible('SP')
 for(const type of ['Bar','Line','Pie','Histogram','Scatter','Heatmap']){
  await page.getByLabel('Chart type').selectOption(type)
  await page.getByLabel('X field').selectOption(['Histogram','Scatter'].includes(type)?'price':'month')
  if(type==='Scatter')await page.getByLabel('Y field').selectOption('total_value')
  await page.getByLabel('Filter column').selectOption('customer_state')
  await page.getByLabel('Exact value').fill('SP')
  await click('Draw chart')
  await page.locator('.explorer canvas').first().waitFor()
  await visible('1 matching row · 0 excluded for blanks')
 }
 await click('Add measure')
 await page.getByLabel('Measure 2',{exact:true}).selectOption('price')
 await click('Run statistics')
 await page.locator('.stats h4,.stats [role=alert]').first().waitFor()
 await visible('Pearson correlation')
 await visible('— · n=1')
 await visible('Monthly sum of total_value')
 assert.equal(await page.locator('.stats tr').filter({hasText:'2026-02'}).locator('td').nth(1).innerText(),'25')
 await visible('Executive summary')
 for(const type of ['HTML','JSON']){
  const pending=page.waitForEvent('download')
  await click('Download '+type+' report')
  const file=await pending
  const content=await readFile(await file.path(),'utf8')
  if(type==='JSON'){
   const report=JSON.parse(content)
   assert.equal(report.dataset,'olist_processed')
   assert.equal(report.trend[0].total,25)
   assert.equal(report.cells[1].r,null)
  }else{
   const preview=await browser.newPage()
   await preview.setContent(content)
   assert.match(await preview.locator('main').innerText(),/total_value averaged 25 across 1 valid row/)
   assert.equal(await preview.locator('table').count(),3)
   await preview.close()
  }
 }
 await click('Generate preview')
 await page.getByText('Observed · Sum of total_value by month',{exact:true}).first().waitFor()
 await page.getByText('Observed · Sum of total_value by customer_state',{exact:true}).first().waitFor()
 await page.getByLabel('Dashboard prompt').fill('Monthly sales')
 await click('Pin chart')
 await click('Pin chart')
 await page.getByLabel('Move later').first().click()
 await page.getByText('Full width',{exact:true}).first().click()
 await page.getByLabel('Shared filter').selectOption('customer_state')
 await page.getByLabel('Shared value').fill('SP')
 await click('Apply to pins')
 await click('Save dashboard')
 await visible('Dashboard saved')
 await page.reload()
 await page.locator('.pinGrid .full canvas').first().waitFor({timeout:5000})
 await page.locator('.pinGrid article').nth(1).locator('canvas').first().waitFor()
 assert.equal(await page.getByLabel('Shared value').inputValue(),'SP')
 await page.setViewportSize({width:390,height:844})
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true)
 await click('Import data')
 await visible('Drop CSV files here')
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true)
 await click('Sign out · sandbox')
 await visible('Welcome back')
 assert.deepEqual(errors,[])
 console.log('Browser workflow passed')
}finally{await browser.close()}
