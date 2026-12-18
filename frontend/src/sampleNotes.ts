// Starter notes so a new user (or a recruiter) can try the full loop in seconds.
export const SAMPLE_NOTES = [
  {
    topic: 'Deep Learning',
    text:
      'Gradient descent lowers the loss by taking steps opposite the gradient. The learning rate sets the step size: ' +
      'too high and the loss bounces or diverges, too low and training is very slow. Dropout randomly turns off ' +
      'neurons during training to reduce overfitting.',
  },
  {
    topic: 'Cybersecurity',
    text:
      'An intrusion detection system (IDS) watches network traffic for attacks. Signature-based IDS matches known ' +
      'attack patterns; anomaly-based IDS learns normal traffic and flags anything unusual, so it can catch new ' +
      'attacks but gives more false positives. Precision matters when false alarms are costly.',
  },
  {
    topic: 'SQL',
    text:
      'INNER JOIN keeps only rows that match in both tables. LEFT JOIN keeps every row from the left table and fills ' +
      'NULL where the right table has no match. GROUP BY with COUNT or SUM summarizes rows; use HAVING to filter groups.',
  },
]
