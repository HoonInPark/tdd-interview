#pragma once

#include "interviewer.h"

#include <string>

class ScriptedTddInterviewer : public Interviewer {
 public:
  ScriptedTddInterviewer();
  ~ScriptedTddInterviewer() override = default;

  bool Done() const override;
  Prompt Current() const override;
  void Submit(std::string const& answer) override;
  InterviewRecord Record() const override;

 private:
  enum class Step {
    kIncrementGoal,
    kTestList,
    kFirstTest,
    kAssertFirst,
    kPublicApi,
    kGreenStrategy,
    kRefactorDebt,
    kOutOfScope,
    kImplementationConstraints,
    kNonTestArtifacts,
    kDone
  };

  void Advance();
  std::string Trim(std::string const& text) const;
  bool StartsWithIgnoreAsciiCase(
      std::string const& text,
      std::string const& prefix
  ) const;
  bool MatchesTestName(std::string const& answer) const;
  bool IsAcceptedGreenStrategy(std::string const& answer) const;
  std::string NumberedTestList() const;
  Prompt PromptFor(Step step) const;
  void AcceptRequired(std::string& dest, std::string const& answer);

  Step step_;
  InterviewRecord rec_;
  std::string extra_;
};
