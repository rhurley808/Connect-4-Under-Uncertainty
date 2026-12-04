import json
from engine import Connect4, MCTSAgent, Rules

MODES = dict(Regular=[], Blind=[Rules.Blindness], Sand=[Rules.Sand],
             Simultaneous=[Rules.Simultaneous], All=[Rules.All])
LEVELS = dict(Easy=32, Medium=120, Hard=450, Expert=1200)


class Match:
    def __init__(self, mode, level):
        self.mode = mode
        self.budget = LEVELS[level]
        self.game = Connect4(MODES[mode])
        self.ai = MCTSAgent(2, MODES[mode])
        self.observe(None)

    def observe(self, action):
        g = self.game
        self.ai.Observe(g.GetState(2), g.GetActions(), action, g.outcome)

    def play(self, col):
        g = self.game
        if g.gameOver or col not in g.GetActions():
            raise ValueError("Choose an open column.")
        if self.mode in ("Simultaneous", "All"):
            reply = self.ai.GetAction(self.budget)
            g.Turn(col, reply)
            self.observe(reply)
            landing = next((c for r,c in g.moves if g.board[r][c]==1), None)
        else:
            g.Turn(col)
            landing = g.moves[-1][1]
            self.observe(None)
            if not g.gameOver:
                reply = self.ai.GetAction(self.budget)
                g.Turn(reply)
                self.observe(reply)
        return self.view(col, landing)

    def view(self, col=None, landing=None):
        g = self.game
        return json.dumps(dict(board=g.GetState(1), legal=g.GetActions(),
                               outcome=g.outcome.name, chosen=col, landing=landing))
