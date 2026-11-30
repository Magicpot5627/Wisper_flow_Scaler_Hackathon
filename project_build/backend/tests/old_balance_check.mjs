// Runs the OLD SplitSync balance formula on the same cases as test_money.py.
function calcDirectBalanceFromData(data, personId) {
  let net = 0;
  for (const e of data.directExpenses.filter(ex => ex.personId === personId)) {
    if (e.paidBy === 'you') {
      net += e.theirShare;
    } else {
      net -= e.yourShare;
    }
  }
  for (const s of data.directSettlements.filter(sx => sx.personId === personId)) {
    if (s.direction === 'they_paid_you') {
      net -= s.amount;
    } else {
      net += s.amount;
    }
  }
  return net;
}
const exp = (amount, myShare, paidBy) => ({ personId: 1, paidBy: paidBy === 'me' ? 'you' : 'them', theirShare: amount - myShare, yourShare: myShare });
const set = (amount, direction) => ({ personId: 1, amount, direction: direction === 'they_paid_me' ? 'they_paid_you' : 'you_paid_them' });
const cases = [
  [[exp(500, 250, 'me')], []],
  [[exp(900, 450, 'them')], []],
  [[exp(1200, 0, 'me')], [set(1200, 'they_paid_me')]],
  [[exp(500, 250, 'me'), exp(300, 300, 'them')], [set(100, 'i_paid_them')]],
];
console.log(JSON.stringify(cases.map(([e, s]) => calcDirectBalanceFromData({ directExpenses: e, directSettlements: s }, 1))));
