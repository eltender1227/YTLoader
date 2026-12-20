# Compila Clawd3D-Windows.exe con MinGW-w64 (cross-compile desde Linux).
# Necesita: g++-mingw-w64-x86-64-posix y libvulkan-dev (solo las cabeceras de Vulkan).
CXX     := x86_64-w64-mingw32-g++
WINDRES := x86_64-w64-mingw32-windres
CXXFLAGS := -std=c++17 -O2 -Wall -idirafter /usr/include
LDFLAGS := -static -static-libgcc -static-libstdc++ -mwindows
LIBS    := -lopengl32 -lgdi32 -luser32 -ld3d12 -ld3d11 -ld3d10 -ld3d9 -ld2d1 -ld3dcompiler -ldxgi -lole32 -luuid
SRC     := $(wildcard src/*.cpp)
OBJ     := $(SRC:src/%.cpp=build/%.o) build/resource.o
OUT     := build/Clawd3D-Windows.exe

all: $(OUT)

build/%.o: src/%.cpp src/common.h
	@mkdir -p build
	$(CXX) $(CXXFLAGS) -c $< -o $@

build/resource.o: src/resource.rc src/clawd.ico
	@mkdir -p build
	cd src && $(WINDRES) resource.rc -O coff -o ../build/resource.o

$(OUT): $(OBJ)
	$(CXX) $(OBJ) -o $@ $(LDFLAGS) $(LIBS)
	x86_64-w64-mingw32-strip $@

clean:
	rm -rf build
