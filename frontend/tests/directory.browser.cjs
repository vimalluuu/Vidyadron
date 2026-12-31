// Run after building, with an existing Playwright installation on NODE_PATH.
const { chromium } = require("playwright");
const { spawn } = require("node:child_process");
const assert = require("node:assert/strict");
const { once } = require("node:events");

async function run() {
  const baseURL = "http://127.0.0.1:34189";
  const server = spawn(process.execPath, ["node_modules/next/dist/bin/next","start","-H","127.0.0.1","-p","34189"],
    {stdio:["ignore","pipe","inherit"], env:{...process.env,NEXT_TELEMETRY_DISABLED:"1"}});
  let browser;
  try {
    await new Promise((resolve,reject)=>{
      server.stdout.on("data",data=>{if(/Ready/i.test(data.toString())) resolve();});
      server.on("exit",()=>reject(Error("Test server stopped")));
      setTimeout(()=>reject(Error("Test server timeout")),20000).unref();
    });
    browser = await chromium.launch({channel:process.env.BROWSER_CHANNEL || "msedge"});
    const page = await browser.newPage({baseURL, serviceWorkers:"block",viewport:{width:500,height:800}});
    await page.route("**/*", route=>{
      const url = new URL(route.request().url());
      if(url.pathname.startsWith("/api/")){
        const anonymous = url.pathname.endsWith("/auth/me");
        return route.fulfill({status:anonymous?401:200,json:anonymous?{}:[],headers:{
          "Access-Control-Allow-Origin":baseURL,"Access-Control-Allow-Credentials":"true"}});
      }
      return url.origin===baseURL?route.continue():route.abort();
    });
    const cdp = await page.context().newCDPSession(page);
    await cdp.send("Emulation.setCPUThrottlingRate",{rate:6});
    const input=page.locator("input[type=search]");
    for(const lang of ["en","mr","hi"]){
      await page.goto("/exams?lang="+lang+"&class=9#content");
      await page.waitForSelector("html[lang="+lang+"]");
      await input.waitFor();
      for(let i=0;i<10;i++){
        await input.fill("");
        await input.focus();
        await page.keyboard.type("NMMS",{delay:0});
        await page.waitForTimeout(550);
        assert.equal(await input.inputValue(),"NMMS");
        const url=new URL(page.url());
        assert.equal(url.searchParams.get("q"),"NMMS");
        assert.equal(url.searchParams.get("class"),"9");
        assert.equal(url.searchParams.get("lang"),lang);
        assert.equal(url.hash,"#content");
        assert.equal(await page.locator("main a.panel").count(),1);
        assert.equal(await page.locator('main a[href*="/exams/nmms"]').count(),1);
      }
      await page.locator("main a.panel").click();
      await page.waitForURL(/\/exams\/nmms/);
      await page.goBack();
      await input.waitFor();
      assert.equal(await input.inputValue(),"NMMS");
      await page.locator("main button.more").first().click();
      await page.waitForURL(url=>!url.searchParams.has("q"));
      assert.equal(await input.inputValue(),"");
      console.log(lang,"10 rapid queries, result, filters, Back and clear passed");
    }
    await cdp.send("Emulation.setCPUThrottlingRate",{rate:1});
    let role="ADMIN";
    const exam={id:1,title:"Maths",mode:"ONLINE",is_published:true,total_marks:100,revision:1,
      selection:{programme:"Scholars",minimum:70,accuracy:0,papers:1,grades:[],seats:1,review:true}};
    const rows=["Shortlisted","Waitlisted","Not eligible"].map((decision,i)=>({
      user_id:i+1,full_name:"Fixture "+i,rank:i+1,score:90-i*15,percent:90-i*15,
      decision,missing:i===2?["Minimum score"]:[],
    }));
    const requests=[];
    await page.route("**/api/v1/**",route=>{
      const path=new URL(route.request().url()).pathname;
      requests.push(path);
      const json=path.endsWith("/auth/me")?{id:10,role,full_name:"Test viewer"}:
        path.endsWith("/exams")?[exam,{id:2,title:"Draft",is_published:false}]:
        path.endsWith("/1/rankings")?rows:undefined;
      return json?route.fulfill({json,headers:{"Access-Control-Allow-Origin":baseURL,
        "Access-Control-Allow-Credentials":"true"}}):route.fallback();
    });
    const dashboard="/dashboard?lang=en&tab=leaderboard";
    await page.goto(dashboard);
    const ranked=page.locator("main ol li");
    await ranked.nth(2).waitFor();
    assert.equal(await page.locator("main select").first().locator("option").count(),1);
    assert.match(await ranked.last().innerText(),/Still needed .*Minimum score/);
    await page.getByLabel("Selection status").selectOption("Waitlisted");
    assert.equal(await ranked.count(),1);
    assert.match(await ranked.first().innerText(),/Fixture 1/);
    role="STUDENT";
    requests.length=0;
    await page.goto(dashboard);
    await page.getByText("Complete the exam to view the leaderboard.").waitFor();
    assert(!requests.some(path=>path.endsWith("/rankings")));
    assert.equal(await ranked.count(),0);
    console.log("Admin rankings, eligibility, filters and student isolation passed");
  } finally {
    await browser?.close();
    if(server.exitCode===null){
      const closed=once(server,"exit");
      server.kill();
      await closed;
    }
  }
}
run().catch(error=>{console.error(error);process.exitCode=1;});
