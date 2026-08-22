#pragma once

#include <string>
#include <vector>

struct Prompt {
  std::string title;
  std::string prompt;
  std::string hint;
  std::string extra;
};

struct InterviewRecord {
  std::string increment_goal;
  std::vector<std::string> test_list;
  std::string first_test;
  std::string assert_first;
  std::string public_api;
  std::string green_strategy;
  std::string refactor_debt;
  std::string out_of_scope;
  std::string implementation_constraints;
  std::string non_test_artifacts;
};

class Interviewer {
 public:
  virtual ~Interviewer() = default;

  virtual bool Done() const = 0;
  virtual Prompt Current() const = 0;
  virtual void Submit(std::string const& answer) = 0;
  virtual InterviewRecord Record() const = 0;
};
