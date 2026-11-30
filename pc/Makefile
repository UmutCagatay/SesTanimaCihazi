# PC model calistirici (Dokuman v2.13, Bolum 7)
# Arduino zip'indeki Edge Impulse SDK'si + modeli Linux'ta derler; ayni int8 modeli WAV uzerinde calistirir.
#
# Hazirlik: Arduino zip'ini (Modeller\ klasoru) bir yere ac, L'yi onun src klasorune ayarla.
#   make L=/yol/SesTanima-Model2_inferencing/src        (ilk derleme ~1 dk, -j2 ile)
#   ./ei_calistir kayit.wav            (suzgec varsayilan = kartla ayni, hpf.h HPF_HZ; --hpf 0 = suzgecsiz)
# Nesne dosyalari depo disinda (OBJ). Model degisince: yeni zip'i ac, OBJ'yi sil, yeniden derle.
#
# Derleme disi birakilanlar: porting (kendi posix_porting.cpp'miz var), CMSIS / esp-nn (ARM / ESP'ye ozel),
# third_party (yalniz baslik), test/ornek dosyalari ve TFLM test yardimcilari mock_micro_graph, kernel_runner
# (birbirine bagli test kodu; linkte "tanimsiz" hatasi veriyor, calistirici kullanmiyor).

L   ?= $(HOME)/ei/lib/SesTanima-Model2_inferencing/src
OBJ ?= $(HOME)/ei/obj

CFLAGS := -O2 -w -DNDEBUG -DTF_LITE_DISABLE_X86_NEON=1 -DEIDSP_USE_CMSIS_DSP=0 -DEIDSP_LOAD_CMSIS_DSP_SOURCES=0 \
          -DEI_CLASSIFIER_TFLITE_ENABLE_CMSIS_NN=0 -I$(L) -I$(L)/edge-impulse-sdk \
          -I$(L)/edge-impulse-sdk/third_party/flatbuffers/include -I$(L)/edge-impulse-sdk/third_party/gemmlowp \
          -I$(L)/edge-impulse-sdk/third_party/ruy -I../esp/cihaz

KAYNAK := $(shell find $(L)/edge-impulse-sdk \( -path '*/porting' -o -path '*/CMSIS' -o -path '*/esp-nn' -o -path '*/third_party' \) -prune \
            -o \( -name '*.c' -o -name '*.cc' -o -name '*.cpp' \) -print | grep -v -e '/test' -e '/example' -e mock_micro_graph -e kernels/kernel_runner) \
          $(wildcard $(L)/tflite-model/*.cpp)
NESNE := $(patsubst $(L)/%,$(OBJ)/%.o,$(KAYNAK))

ei_calistir: $(OBJ)/ei_calistir.o $(OBJ)/posix_porting.o $(NESNE)
	g++ -o $@ $^ -lm

$(OBJ)/%.c.o: $(L)/%.c
	@mkdir -p $(dir $@); gcc $(CFLAGS) -std=c11 -c $< -o $@
$(OBJ)/%.cc.o: $(L)/%.cc
	@mkdir -p $(dir $@); g++ $(CFLAGS) -std=c++17 -c $< -o $@
$(OBJ)/%.cpp.o: $(L)/%.cpp
	@mkdir -p $(dir $@); g++ $(CFLAGS) -std=c++17 -c $< -o $@
$(OBJ)/ei_calistir.o: ei_calistir.cpp ../esp/cihaz/hpf.h
	@mkdir -p $(OBJ); g++ $(CFLAGS) -std=c++17 -c $< -o $@
$(OBJ)/posix_porting.o: posix_porting.cpp
	@mkdir -p $(OBJ); g++ $(CFLAGS) -std=c++17 -c $< -o $@
