/* Sharing few boards among many groups: pure functions, no page. */
(function (root) {
  'use strict';

  // Whole groups needed for `children`, `size` children each (the last may be smaller).
  function groupCount(children, size) {
    if (!(children >= 1) || !(size >= 1)) return 0;
    return Math.ceil(children / size);
  }

  // Each round, as many groups as there are boards measure; the rest predict and rehearse.
  // `groups` and `boards` are lists of labels. Returns [{round, slots: [{group, board|null}]}].
  function rotation(groups, boards) {
    if (!groups.length || !boards.length) return [];
    var per = boards.length, rounds = [];
    for (var r = 0; r < Math.ceil(groups.length / per); r++) {
      rounds.push({
        round: r + 1,
        slots: groups.map(function (g, i) {
          return { group: g, board: i >= r * per && i < (r + 1) * per ? boards[i - r * per] : null };
        })
      });
    }
    return rounds;
  }

  root.LabClassroom = { groupCount: groupCount, rotation: rotation };
})(typeof window !== 'undefined' ? window : this);
