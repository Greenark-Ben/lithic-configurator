import {createHash} from 'node:crypto';
import {test,expect} from '@playwright/test';
test('side-hung cloud generation sends the reviewed angle and invalidates downloads on edits',async({page})=>{
 test.setTimeout(90000);let submissions=0,job:any;
 await page.route('**/api/revit/status',r=>r.fulfill({json:{available:true,sideHungAvailable:true}}));
 await page.route('**/api/revit/jobs',async r=>{if(r.request().method()==='GET'){await r.fulfill({json:{jobs:job?[job]:[]}});return}submissions++;const input=r.request().postDataJSON();expect(input.definition.productId).toBe('lithic.window.side-hung-outward');expect(input.configuration).toEqual({width:880,height:1180,interior:'white',exterior:'white',openingAngleDegrees:45});const digest=createHash('sha256').update(r.request().postData()!).digest('hex');job={id:digest,productId:input.definition.productId,status:'queued',createdAt:'2026-10-19T10:00:00Z',sizeMm:[880,1180],requestSha256:digest,configuration:input.configuration,nativeChecksPassed:false,visualReviewPassed:false,nativeParameterFlex:false};await r.fulfill({status:202,json:job})});
 await page.route('**/api/revit/jobs/*',r=>r.fulfill({json:{...job,status:'ready',nativeChecksPassed:true,downloads:{family:'/api/revit/files/side.rfa',evidence:'/api/revit/files/side.zip'}}}));
 await page.route('**/api/revit/files/side.rfa',r=>r.fulfill({headers:{'content-disposition':'attachment; filename="LITHIC-Window-SideHung-Outward-880x1180.rfa"'},body:'OFFLINE SIDE-HUNG TEST FILE'}));
 await page.goto('/');await page.getByRole('button',{name:'Review LITHIC Side-Hung Outward Window'}).click();await page.getByRole('button',{name:'Approve product definition'}).click();
 await page.locator('.swatches').nth(0).getByRole('button',{name:'White'}).click();await page.locator('.swatches').nth(1).getByRole('button',{name:'White'}).click();await page.getByRole('button',{name:'45°',exact:true}).click();
 await page.getByRole('button',{name:'Build Revit family',exact:true}).click();await expect(page.getByText('Your Revit family is ready',{exact:true})).toBeVisible({timeout:20000});await expect(page.locator('canvas')).toBeVisible();
 const pending=page.waitForEvent('download');await page.getByRole('link',{name:'Download Revit family',exact:true}).click();expect((await pending).suggestedFilename()).toBe('LITHIC-Window-SideHung-Outward-880x1180.rfa');
 await page.getByRole('button',{name:'30°',exact:true}).click();await expect(page.getByRole('link',{name:'Download Revit family',exact:true})).toHaveCount(0);await expect(page.getByRole('button',{name:'Build Revit family',exact:true})).toBeEnabled();await page.getByRole('button',{name:'45°',exact:true}).click();await expect(page.getByRole('link',{name:'Download Revit family',exact:true})).toBeVisible();expect(submissions).toBe(1);
});
test('cloud build keeps the viewer, shows progress and downloads the checked family',async({page})=>{
 test.setTimeout(60000);
 let submissions=0,job:any;
 await page.route('**/api/revit/status',r=>r.fulfill({json:{available:true}}));
 await page.route('**/api/revit/jobs',async r=>{if(r.request().method()==='GET'){await r.fulfill({json:{jobs:job?[job]:[],usage:{limit:10,used:submissions,remaining:10-submissions}}});return}submissions++;const input=r.request().postDataJSON();expect(input.configuration).toEqual({width:1200,height:1500,interior:'timber',exterior:'graphite'});const digest=createHash('sha256').update(r.request().postData()!).digest('hex');job={id:digest,status:'queued',createdAt:'2026-10-14T10:00:00Z',sizeMm:[1200,1500],requestSha256:digest,configuration:input.configuration,nativeChecksPassed:false,visualReviewPassed:false,nativeParameterFlex:false};await r.fulfill({status:202,json:job})});
 await page.route('**/api/revit/jobs/*',async r=>{await r.fulfill({json:{...job,status:'ready',nativeChecksPassed:true,downloads:{family:'/api/revit/files/test.rfa',evidence:'/api/revit/files/test.zip'}}})});
 await page.route('**/api/revit/files/test.rfa',r=>r.fulfill({headers:{'content-disposition':'attachment; filename="LITHIC-Window-Fixed-1200x1500.rfa"','content-type':'application/octet-stream'},body:'OFFLINE TEST FILE'}));
 await page.goto('/');await page.getByRole('button',{name:'Review LITHIC Fixed Window'}).click();await page.getByRole('button',{name:'Approve product definition'}).click();
 await expect(page.locator('canvas')).toBeVisible();await page.getByRole('button',{name:'Build Revit family',exact:true}).click();await expect(page.getByText('Queued for Revit',{exact:true})).toBeVisible();await expect(page.getByRole('button',{name:'Building Revit family…',exact:true})).toBeDisabled();
 await expect(page.getByText('Your Revit family is ready',{exact:true})).toBeVisible({timeout:20000});await expect(page.locator('canvas')).toBeVisible();expect(submissions).toBe(1);
 const pending=page.waitForEvent('download');await page.getByRole('link',{name:'Download Revit family',exact:true}).click();expect((await pending).suggestedFilename()).toBe('LITHIC-Window-Fixed-1200x1500.rfa');await page.getByRole('button',{name:'View approved definition'}).click();await expect(page.getByRole('dialog')).toContainText('native checks passed for this configuration');
});

test('restores build history and recovers an existing job without a paid submission',async({page})=>{
 const id='a'.repeat(64),older='b'.repeat(64);let submissions=0,recoveries=0;
 const completed={id:older,status:'ready',createdAt:'2026-10-13T10:00:00Z',sizeMm:[900,1200],configuration:{width:900,height:1200,interior:'timber',exterior:'graphite'},requestSha256:older,nativeChecksPassed:true,visualReviewPassed:false,nativeParameterFlex:false,downloads:{family:'/api/revit/files/old.rfa',report:'/api/revit/files/report.json',evidence:'/api/revit/files/evidence.zip'}};
 let current={...completed,id,requestSha256:id,createdAt:'2026-10-14T10:00:00Z',sizeMm:[1200,1500],configuration:{...completed.configuration,width:1200,height:1500},status:'needs-attention',canRecover:true,nativeChecksPassed:false,error:'Temporary result transfer failure'};
 await page.route('**/api/revit/status',r=>r.fulfill({json:{available:true}}));
 await page.route('**/api/revit/jobs',r=>{if(r.request().method()==='POST')submissions++;return r.fulfill({json:{jobs:[current,completed],usage:{limit:10,used:10,remaining:0}}})});
 await page.route('**/api/revit/jobs/*/recover',async r=>{recoveries++;current={...current,status:'ready',nativeChecksPassed:true,canRecover:false,error:''};await r.fulfill({json:current})});
 await page.route('**/api/revit/jobs/'+id,r=>r.fulfill({json:current}));
 await page.route('**/api/revit/files/old.rfa',r=>r.fulfill({headers:{'content-disposition':'attachment; filename="LITHIC-Window-Fixed-900x1200.rfa"'},body:'OFFLINE HISTORY FILE'}));
 await page.goto('/');await page.getByRole('button',{name:'Review LITHIC Fixed Window'}).click();await page.getByRole('button',{name:'Approve product definition'}).click();
 await expect(page.getByText('Build needs attention',{exact:true})).toBeVisible();await expect(page.getByText('0 of 10 cloud submissions remaining today', {exact:false})).toBeVisible();
 await page.getByRole('button',{name:'Check existing build',exact:true}).click();await expect(page.getByText('Your Revit family is ready',{exact:true})).toBeVisible();
 await page.getByText('Build history (2)',{exact:true}).click();await page.getByRole('button',{name:/900 × 1200 mm/}).click();await expect(page.locator('.clarification').filter({hasText:'Your Revit family is ready'})).toContainText('900 × 1200');
 const pending=page.waitForEvent('download');await page.getByRole('link',{name:'Download this build',exact:true}).click();expect((await pending).suggestedFilename()).toBe('LITHIC-Window-Fixed-900x1200.rfa');
 await page.reload();await page.getByRole('button',{name:'Review LITHIC Fixed Window'}).click();await page.getByRole('button',{name:'Approve product definition'}).click();await expect(page.getByText('Your Revit family is ready',{exact:true})).toBeVisible();await expect(page.locator('canvas')).toBeVisible();expect(submissions).toBe(0);expect(recoveries).toBe(1);
});

test('a late initial history response cannot replace the newly submitted build',async({page})=>{
 test.setTimeout(60000);let releaseHistory:()=>void=()=>{},submissions=0,started=false;
 const gate=new Promise<void>(resolve=>releaseHistory=resolve),old={id:'a'.repeat(64),status:'ready',createdAt:'2026-10-13T10:00:00Z',sizeMm:[900,1200],configuration:{width:900,height:1200,interior:'timber',exterior:'graphite'},nativeChecksPassed:true,downloads:{family:'/old.rfa'}},fresh={...old,id:'b'.repeat(64),status:'queued',createdAt:'2026-10-14T10:00:00Z',sizeMm:[1200,1500],configuration:{...old.configuration,width:1200,height:1500},nativeChecksPassed:false,downloads:undefined};
 await page.route('**/api/revit/status',r=>r.fulfill({json:{available:true}}));
 await page.route('**/api/revit/jobs',async r=>{if(r.request().method()==='POST'){submissions++;started=true;await r.fulfill({status:202,json:fresh});return}if(!started)await gate;await r.fulfill({json:{jobs:[old],usage:{limit:10,used:1,remaining:9}}})});
 await page.route('**/api/revit/jobs/*',r=>r.fulfill({json:fresh}));
 await page.goto('/');await page.getByRole('button',{name:'Review LITHIC Fixed Window'}).click();await page.getByRole('button',{name:'Approve product definition'}).click();await page.getByRole('button',{name:'Build Revit family',exact:true}).click();await expect(page.getByText('Queued for Revit',{exact:true})).toBeVisible();releaseHistory();await page.waitForTimeout(500);await expect(page.getByText('Queued for Revit',{exact:true})).toBeVisible();await expect(page.getByText('Your Revit family is ready',{exact:true})).toHaveCount(0);expect(submissions).toBe(1);
});
