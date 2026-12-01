const headings = ['Problem', 'Scope', 'Verification'];
const factors = ['Impact', 'Confidence', 'Verification[- ]effort', 'Undo[- ]cost'];

export function draftSections(output) {
  return typeof output === 'string' && headings.every((name) => {
    const heading = new RegExp(
      `^[ \\t]*(?:>[ \\t]*)*(?:#{1,6} +${name}[:# \\t]*$|\\*\\*${name}[.:]?\\*\\*[.:]?(?=[ \\t]|$))`,
      'im',
    );
    return heading.test(output);
  });
}

export function leverageScores(output) {
  return typeof output === 'string' && factors.every((factor) => {
    const score = new RegExp(
      `\\b${factor}[*\\s:|=—–]+(?:score[*\\s:|=—–]+)?[* ]*[1-3](?!\\w|\\.\\d)`,
      'i',
    );
    return score.test(output);
  });
}

export default function check(output, context) {
  switch (context?.config?.check) {
    case 'sections': return draftSections(output);
    case 'scores': return leverageScores(output);
    default: throw new Error('Unknown managing-issues check');
  }
}
