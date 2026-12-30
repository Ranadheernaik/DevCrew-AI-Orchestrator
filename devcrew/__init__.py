"""devcrew: a small multi-agent AI dev team.

Pipeline (mirrors the classic PM -> {analyst, research, planning} -> coder ->
tester -> reviewer -> (loop or done) graph):

    USER
      |
      v
  ProjectManagerAgent          -- breaks the task down, assigns subtasks
      |
  +---+---------------+--------------+
  v                   v              v
CodeAnalystAgent  ResearchAgent  PlanningAgent
  +---------------+--------------+
      |
      v
  CoderAgent                    -- writes/edits code, returns file diffs
      |
      v
  TestAgent                     -- writes tests, optionally executes them
      |
      v
  ReviewerAgent                 -- approve / request changes
      |
   approved? --no--> back to CoderAgent (up to N rounds)
      |
     yes
      |
      v
  FINAL RESULT (report.md + patched files on disk)
"""

__version__ = "0.1.0"
