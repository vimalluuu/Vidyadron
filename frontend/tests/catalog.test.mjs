import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync, readdirSync } from "node:fs";
import messages from "../app/messages.json" with {type:"json"};
import { exams, matchExam } from "../app/exams/catalog.ts";
import { questions, score } from "../app/mock-tests/practice.ts";

test("class guidance and name search", () => {
  const matches = (q, grade) => exams.filter(e => matchExam(e, q, grade)).map(e => e.slug);
  assert.equal(new Set(exams.map(e => e.slug)).size, exams.length);
  assert.deepEqual(matches("MHT-CET","9"),["mht-cet-pcb","mht-cet-pcm"]);
  assert.deepEqual(matches("NEET","After MBBS"),["neet-pg"]);
  assert.deepEqual(matches("msce","7"),["msce"]);
  assert.deepEqual(matches("msce","6"),[]);
  assert.deepEqual(matches("SBI PO",""),["banking"]);
  assert.deepEqual(matches("rrb","Undergraduate"),["rrb"]);
});

test("practice marks count only correct answers", () => {
  assert.equal(score([]),0);
  assert.equal(score([1,3,0,2,1]),questions.length);
  assert.equal(score([0,3]),1);
});

test("Marathi and Hindi cover the interface, guides and practice explanations", () => {
  for (const [key, pair] of Object.entries(messages)) {
    assert.equal(pair.length, 2, key);
    assert.ok(pair.every(value=>value.trim() && !value.includes("�")), key);
  }
  const check = key => assert.ok(Object.hasOwn(messages,key.trim()), key);
  for (const file of readdirSync("app", {recursive:true}).filter(name=>name.endsWith(".tsx"))) {
    const source = readFileSync("app/"+file,"utf8");
    for (const [,key] of source.matchAll(/(?:\btr\(|<Text>\{)"([^"]+)"/g)) check(key);
  }
  for (const exam of exams) check(exam.name);
  for (const question of questions) {
    check(question.prompt);
    check(question.explanation);
  }
});

import { study, language, localRange } from "../app/exams/languages.ts";

test("all supplied preparation groups and regional guidance", () => {
  const senior = ["9","10","11","12"];
  const middle = ["4","5","6","7","8","9"];
  const college = ["11","12","Undergraduate"];
  const levels = [["4","7"],senior,["6","9"],["6"],middle,middle,["10"],senior,senior,senior,senior,["After MBBS"],senior,senior,college,college,college,college,[],college];
  assert.deepEqual(exams.slice(0,20).map(e=>e.levels),levels);
  assert.deepEqual(Object.keys(study).sort(),exams.map(e=>e.slug).sort());
  for (const exam of exams) assert.ok(study[exam.slug].every(text=>text.length>20));
  assert.equal(language("unknown"),"en");
  assert.equal(localRange(levels[0],"mr"),"इयत्ता 4 आणि 7");
  const matches = query=>exams.filter(e=>matchExam(e,query,"",study[e.slug].join(" "))).map(e=>e.slug);
  assert.deepEqual(matches("रेल्वे"),["rrb"]);
  assert.deepEqual(matches("छात्रवृत्ति"),["msce","nmms","sarathi"]);
  const notice = {title:"State test",name:"Maharashtra",levels:["4","7"]};
  assert.ok(matchExam(notice,"Maharashtra","4"));
  assert.ok(!matchExam(notice,"Maharashtra","5"));
});
