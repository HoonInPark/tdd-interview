#include "file-brief-sink.h"

#include <filesystem>
#include <fstream>
#include <stdexcept>

FileBriefSink::FileBriefSink(std::string path, bool allow_overwrite)
    : path_(std::move(path)), allow_overwrite_(allow_overwrite) {
  RejectIfExists();
}

void FileBriefSink::Write(std::string const& markdown) {
  RejectIfExists();

  std::ofstream out(path_, std::ios::out | std::ios::binary | std::ios::trunc);
  if (!out) {
    throw std::runtime_error("출력 파일을 열 수 없습니다: " + path_);
  }
  out << markdown;
  if (!out) {
    throw std::runtime_error("출력 파일을 쓰지 못했습니다: " + path_);
  }
}

void FileBriefSink::RejectIfExists() const {
  if (allow_overwrite_) {
    return;
  }
  if (std::filesystem::exists(path_)) {
    throw std::runtime_error("출력 파일이 이미 존재합니다: " + path_);
  }
}
