#pragma once

#include "brief-sink.h"

#include <string>

class FileBriefSink : public BriefSink {
 public:
  FileBriefSink(std::string path, bool allow_overwrite);
  ~FileBriefSink() override = default;

  void Write(std::string const& markdown) override;

 private:
  void RejectIfExists() const;

  std::string path_;
  bool allow_overwrite_;
};
