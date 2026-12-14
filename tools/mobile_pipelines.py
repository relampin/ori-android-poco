"""Count DXVK pipeline outcomes in the Android trial without logging guest messages."""
import hashlib

def instrument(src,gen,files,flags):
    for rel,pin,inject in (
        ("dxvk/dxvk_graphics.cpp","c8776296812393daa78536fa0de4d567cca81b60d5c853e67eec58878e85e5a9",graphics),
        ("util/log/log.cpp","2f6a42e32617abd7e79b844e73f844d18376dbf1375f3dc383dde55367121a0f",logger)):
        original=src/rel
        data=original.read_text(encoding="utf8")
        if hashlib.sha256(data.encode("utf8")).hexdigest()!=pin:
            raise RuntimeError("Unexpected DXVK source for graphics counters: "+rel)
        trial=gen/("mobile_"+original.name)
        data=inject(data)
        if not trial.exists() or trial.read_text(encoding="utf8")!=data:
            trial.write_text(data,encoding="utf8")
        files.remove(original)
        files.add(trial)
        flags.extend(["-I",str(original.parent)])

def graphics(data):
    prep="""#include <atomic>
namespace {
std::atomic<unsigned> readyPipelines{}, invalidPipelines{}, failedPipelines{};
}
extern "C" void oriPipelineStats(unsigned *result){
    result[0]=readyPipelines.load(std::memory_order_relaxed);
    result[1]=invalidPipelines.load(std::memory_order_relaxed);
    result[2]=failedPipelines.load(std::memory_order_relaxed);
}
"""
    point="if (!this->validatePipelineState(state))\n      return nullptr;"
    create="VkPipeline newPipelineHandle = this->createPipeline(state, renderPass);"
    assert data.count(point)==data.count(create)==1
    return prep+data.replace(point,"if (!this->validatePipelineState(state)) {\n      invalidPipelines++;return nullptr;\n    }").replace(
        create, create+"\n    if(newPipelineHandle)readyPipelines++; else failedPipelines++;")

def logger(data):
    point="std::lock_guard<dxvk::mutex> lock(m_mutex);"
    assert data.count(point)==1
    return "#include <android/log.h>\n"+data.replace(point,point+"""
      // The strings below are fixed codes. Do not print raw errors, paths, shader names or application data.
      if(level==LogLevel::Error || level==LogLevel::Warn){
        static const char* const terms[]={"compile pipeline","Shader","shader","format","Format","resource","Resource",
            "Sampler","sampler","buffer","Buffer","descriptor","feature","blend","Barrier","unsupported","other"};
        static unsigned counters[2][sizeof terms/sizeof *terms]={};
        unsigned i=0;
        while(i+1<sizeof terms/sizeof *terms && message.find(terms[i])==std::string::npos)i++;
        unsigned n=++counters[level==LogLevel::Error][i];
        if(!(n&(n-1)) && n<=4096)
          __android_log_print(ANDROID_LOG_INFO,"OriTextures","DXVK level=%u group=%s count=%u",
            unsigned(level),terms[i],n);
      }
""")
