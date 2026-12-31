export const grades = ["Nursery", "LKG", "UKG", ...Array.from({length:12}, (_,i) => String(i+1)), "Undergraduate", "After MBBS"];
export const classNameFor = (grade: string) => Number(grade) ? "Class " + grade : grade;
const senior = grades.slice(11,15);
const college = grades.slice(13,16);
const middle = grades.slice(6,12);
const subjects = ["Mathematics", "Science", "English", "General Knowledge"];
export const olympiads = subjects.map((subject, i) => ({
  slug: subject.toLowerCase().replace(" ", "-"), title: subject + " Olympiad",
  name: "Vidyadron " + subject + " practice", category: 1, levels: grades.slice(3,15),
  focus: ["Number sense, patterns, geometry and problem solving", "Observation, living systems, matter and energy", "Vocabulary, grammar and reading comprehension", "Geography, history, culture and everyday science"][i],
}));

export const exams = [
  {slug:"msce",title:"MSCE Scholarship",name:"Maharashtra State Council of Examination",category:0,levels:["4","7"],focus:"Practise language, arithmetic and visual reasoning. Alternate short calculation drills with reading questions."},
  {slug:"nmms",title:"NMMS",name:"National Means-cum-Merit Scholarship",category:0,levels:senior,focus:"Balance mental ability practice with mathematics, science and social studies. Keep a list of patterns you miss."},
  {slug:"jnvst",title:"JNVST",name:"Jawahar Navodaya Vidyalaya Selection Test (JNV)",category:2,levels:["6","9"],focus:"Start with non-verbal reasoning and reading. Revise class-level arithmetic before working on timed sets."},
  {slug:"aissee",title:"AISSEE",name:"All India Sainik Schools Entrance Examination",category:3,levels:["6"],focus:"Work on number problems, language, general awareness and visual puzzles. Check the admission notice for the school you want."},
  {slug:"mts",title:"MTS",name:"Middle School Talent Search Examination",category:0,levels:middle,focus:"Use short, mixed sets of maths and logical reasoning questions to build confidence with unfamiliar problems."},
  {slug:"hbbvc",title:"HBBVC",name:"Homi Bhabha Balvaidnyanik Competition",category:1,levels:middle,focus:"Connect classroom science with daily observations. Record a prediction, an observation and a conclusion for each experiment."},
  {slug:"ntse",title:"NTSE",name:"National Talent Search Examination",category:0,levels:["10"],focus:"Use mental ability and scholastic aptitude exercises for practice. Check for a current notice before planning an application."},
  {slug:"sarathi",title:"SARATHI",name:"Chhatrapati Shahu Maharaj Research, Training and Human Development Institute",category:0,levels:senior,focus:"Identify the specific scholarship or training programme first. Review its latest notice and prepare a document checklist."},
  {slug:"nda",title:"NDA & NA",name:"National Defence Academy and Naval Academy",category:3,levels:senior,focus:"Build a daily mathematics routine. Rotate English comprehension, general science, geography and history exercises."},
  {slug:"neet-ug",title:"NEET UG",name:"National Eligibility cum Entrance Test — Undergraduate",category:2,levels:senior,focus:"Review biology diagrams, practise physics calculations and connect chemistry formulas with worked problems."},
  {slug:"mht-cet-pcb",title:"MHT CET PCB",name:"Maharashtra Common Entrance Test — Physics, Chemistry and Biology",category:2,levels:senior,focus:"Combine biology recall with timed physics and chemistry sets. Review mistakes by chapter."},
  {slug:"neet-pg",title:"NEET PG",name:"National Eligibility cum Entrance Test — Postgraduate",category:2,levels:["After MBBS"],focus:"Plan a subject-wise revision calendar. Use mixed case questions to identify topics needing another review."},
  {slug:"jee",title:"JEE Main & Advanced",name:"Joint Entrance Examination",category:2,levels:senior,focus:"Practise multi-step mathematics, physics and chemistry problems. Compare different solutions and keep a log of avoidable errors."},
  {slug:"mht-cet-pcm",title:"MHT CET PCM",name:"Maharashtra Common Entrance Test — Physics, Chemistry and Mathematics",category:2,levels:senior,focus:"Practise algebra and calculus with timed physics and chemistry questions. Check the units in each answer."},
  {slug:"cds",title:"CDS",name:"Combined Defence Services Examination",category:3,levels:college,focus:"Read an editorial daily and revise general knowledge. Check the papers for your chosen academy before planning mathematics practice."},
  {slug:"upsc",title:"UPSC",name:"Union Public Service Commission",category:4,levels:college,focus:"Choose the relevant recruitment notice. For civil services, start with foundational history, polity and geography reading."},
  {slug:"mpsc",title:"MPSC Rajyaseva",name:"Maharashtra Public Service Commission",category:4,levels:college,focus:"Prepare concise notes on Maharashtra geography and history, then work through aptitude exercises."},
  {slug:"ssc",title:"SSC",name:"Staff Selection Commission — CGL, GD, CHSL and MTS",category:4,levels:college,focus:"Select a recruitment track and practise arithmetic, general awareness, English and reasoning in short timed sets."},
  {slug:"banking",title:"Banking Exams",name:"SBI PO, IBPS, RRB and RBI exams",category:4,levels:[],focus:"Choose a bank and post first. Practise data interpretation, reasoning and English using timed sectional exercises."},
  {slug:"rrb",title:"Railway RRB",name:"Railway Recruitment Board — NTPC and Group D",category:4,levels:college,focus:"Compare the post notices before preparing. Work on mental arithmetic, general science and reasoning."},
  {slug:"cuet",title:"CUET UG",name:"Common University Entrance Test — Undergraduate",category:2,levels:[],focus:"List the university courses you want. Use their subject requirements to plan language and domain practice."},
  ...olympiads,
];

export type ExamGuide = typeof exams[number];
export function classRange({levels}: ExamGuide) {
  if (!levels.length) return "Check programme notice";
  if (levels.length === 1) return classNameFor(levels[0]);
  const last = levels[levels.length - 1];
  if (last === "Undergraduate") return "Class 11 to undergraduate";
  return "Classes " + levels[0] + (levels.length === 2 ? " & " : "–") + last;
}
export function matchExam(exam: Pick<ExamGuide,"title" | "name" | "levels">, keyword: string, grade: string, keywords = "") {
  const normal = (s: string) => s.toLowerCase().normalize().replace(/[^\p{L}\p{M}\p{N}]/gu, "");
  return (!grade || exam.levels.includes(grade)) && normal(exam.title + exam.name + keywords).includes(normal(keyword));
}
