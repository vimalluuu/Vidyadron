export const questions = [
  { prompt:"A school buys 6 packs of 15 notebooks each. It gives away 24 notebooks. How many remain?", choices:["54","66","76","90"], answer:1, explanation:"There are 6 × 15 = 90 notebooks. Subtract 24 to get 66." },
  { prompt:"Which number comes next in the pattern 3, 8, 15, 24, …?", choices:["31","32","33","35"], answer:3, explanation:"The gaps are consecutive odd numbers. Add 11 to 24 after the gaps of 5, 7 and 9." },
  { prompt:"A cold glass of water develops droplets on the outside. What formed them?", choices:["Condensation","Melting","Evaporation","Freezing"], answer:0, explanation:"Water vapour in the air cools at the glass and changes into liquid droplets." },
  { prompt:"Choose the correct verb. Each of the runners ___ a number.", choices:["have","are","has","were"], answer:2, explanation:"The subject ‘each’ takes a singular verb, so the correct choice is ‘has’." },
  { prompt:"A rectangle has a perimeter of 30 cm and a length of 9 cm. What is its area?", choices:["45 cm²","54 cm²","60 cm²","72 cm²"], answer:1, explanation:"The length and width add up to 15 cm. The width is 6 cm, so the area is 9 × 6 = 54 cm²." },
];

export function score(answers: (number | undefined)[]) {
  return questions.filter((q,i) => q.answer === answers[i]).length;
}
