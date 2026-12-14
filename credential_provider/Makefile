# Makefile for building VoiceCredentialProvider.dll and test harness
CXX = g++
CXXFLAGS = -O2 -Wall -std=c++17
LDFLAGS = -shared -static -static-libgcc -static-libstdc++ -lole32 -loleaut32 -luuid -lshlwapi -lgdi32 -lsecur32 -ladvapi32 -lcredui -lwinmm
TEST_LDFLAGS = -static -static-libgcc -static-libstdc++ -lole32 -loleaut32 -luuid -lshlwapi -lgdi32 -lsecur32 -ladvapi32 -lcredui -lwinmm

DLL_SOURCES = dllmain.cpp VoiceCredentialProvider.cpp VoiceCredential.cpp NamedPipeClient.cpp
DLL_TARGET = VoiceCredentialProvider.dll
DEF_FILE = VoiceCredentialProvider.def

TEST_SOURCES = test_credential_provider.cpp VoiceCredential.cpp NamedPipeClient.cpp
TEST_TARGET = test_credential_provider.exe

all: $(DLL_TARGET) $(TEST_TARGET)

$(DLL_TARGET): $(DLL_SOURCES) $(DEF_FILE)
	$(CXX) $(CXXFLAGS) -shared -o $@ $(DLL_SOURCES) $(DEF_FILE) $(LDFLAGS)

$(TEST_TARGET): $(TEST_SOURCES)
	$(CXX) $(CXXFLAGS) -o $@ $(TEST_SOURCES) $(TEST_LDFLAGS)

test: $(TEST_TARGET) $(DLL_TARGET)
	./$(TEST_TARGET)

clean:
	-python -c "import os; [os.remove(f) for f in ('$(DLL_TARGET)','$(TEST_TARGET)') if os.path.exists(f)]"

.PHONY: all test clean
