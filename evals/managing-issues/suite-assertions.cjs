module.exports = [
  { type: 'javascript', value: 'file://./suite-checks.mjs', metric: 'Draft sections', config: { check: 'sections' } },
  { type: 'javascript', value: 'file://./suite-checks.mjs', metric: 'Leverage scores', config: { check: 'scores' } },
];
