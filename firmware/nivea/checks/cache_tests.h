#pragma once
#include "cache_record.h"
#include "cache_files.h"
#include <zlib.h>
#include <fstream>
#include <iterator>
#include <vector>
#include <cassert>
namespace CacheTests {
using BridgeClient::CacheHeader;
inline z_stream stream() {
    z_stream z{};
    z.zalloc=[](void*,unsigned count,unsigned size)->void*{return std::calloc(count,size);};
    z.zfree=[](void*,void *block){std::free(block);};
    return z;
}
inline void save(const std::string &file,const std::string &raw,bool compress,unsigned revision=0){
    BridgeClient::CacheEnvelope h{{7,uint32_t(raw.size()),uint32_t(crc32(0,(const Bytef*)raw.data(),raw.size()))},revision};
    std::vector<char> payload(raw.begin(),raw.end());
    if(compress){
        auto z=stream();assert(deflateInit2(&z,1,Z_DEFLATED,-15,8,Z_DEFAULT_STRATEGY)==Z_OK);
        payload.resize(2200);
        z.next_in=(Bytef*)raw.data();z.avail_in=raw.size();
        z.next_out=(Bytef*)payload.data();z.avail_out=payload.size();
        assert(deflate(&z,Z_FINISH)==Z_STREAM_END);
        payload.resize(z.total_out);assert(deflateEnd(&z)==Z_OK);
    }
    assert(CacheFiles::write(std::fopen(file.c_str(),"wb"), &h, BridgeClient::CacheEnvelope::size(revision), payload.data(), payload.size()));
}
inline bool load(const std::string &file,bool compressed,Sync::Receiver &r,unsigned generation,int64_t at, Sync::Slot slot=Sync::Quota,unsigned revision=0){
    std::ifstream f(file,std::ios::binary);
    BridgeClient::CacheEnvelope envelope{};
    size_t headerSize=BridgeClient::CacheEnvelope::size(revision);
    if(!f.read((char*)&envelope,headerSize))return false;
    CacheHeader h{};
    std::vector<char> payload((std::istreambuf_iterator<char>(f)),{});
    if (!BridgeClient::CacheEnvelope::decode(&envelope,headerSize+payload.size(),generation,revision,h))return false;
    if(compressed){
        std::vector<char> raw(h.length);
        auto z=stream();if(inflateInit2(&z,-15)!=Z_OK)return false;
        z.next_in=(Bytef*)payload.data();z.avail_in=payload.size();
        z.next_out=(Bytef*)raw.data();z.avail_out=raw.size();
        int status=inflate(&z,Z_FINISH);
        bool valid=status==Z_STREAM_END && z.total_out==h.length && !z.avail_in;
        inflateEnd(&z);if(!valid)return false;
        raw.swap(payload);
    }
    return BridgeClient::restorePacket(r,slot,generation,h,payload.data(),payload.size(),
                                       crc32(0,(const Bytef*)payload.data(),payload.size()),at);
}
inline void musicRecovery(const std::string &songA,const std::string &songB,int64_t at) {
    using namespace Sync;
    for (bool compressed : {false,true}) {
        std::string path=std::string(std::getenv("NIVEA_CACHE_TEST_DIR"))+"/music-cache.bin";
        Receiver live;
        BridgeClient::WriteWindow writes;
        auto update=[&](Receiver &r,const std::string &raw,const char *result) {
            assert(!strcmp(r.accept(raw.data(),raw.size(),ComputerMusic,Origin::Bridge,at+60000,true),result));
        };
        update(live,songA,"OK");
        assert(writes.due(0));
        save(path,songA,compressed);
        writes.started(0);
        update(live,songB,"OK");
        live.entries[ComputerMusic].online=false;
        assert(!writes.due(30000) && !load(path,compressed,live,7,at+60000,ComputerMusic));
        Receiver reboot;
        assert(load(path,compressed,reboot,7,at,ComputerMusic));
        assert(reboot.entries[ComputerMusic].at < live.entries[ComputerMusic].at);
        update(reboot,songB,"OK");
        update(reboot,songA,"OLD_PACKET");
        assert(writes.due(300000));
        save(path,songB,compressed);
        Receiver settled;
        assert(load(path,compressed,settled,7,at+60000,ComputerMusic));
        assert(settled.entries[ComputerMusic].at==live.entries[ComputerMusic].at);
    }
    std::puts("PASS music A/B: offline RAM B; pre-window reboot A; reconnect B; reject A; durable B.");
}
inline void run(const std::string &first,const std::string &second,int64_t at){
    const char *dir=std::getenv("NIVEA_CACHE_TEST_DIR");assert(dir);
    for(bool compressed:{false,true}){
        auto a=std::string(dir)+"/cache-test-A.bin",b=std::string(dir)+"/cache-test-B.bin";
        save(a,first,compressed);save(b,second,compressed);
        Sync::Receiver fresh;assert(load(b,compressed,fresh,7,at));
        assert(!load(a,compressed,fresh,7,at));assert(fresh.quality(Sync::Quota,at)==Sync::Quality::Cached);
        std::fstream bad(b,std::ios::binary|std::ios::in|std::ios::out);
        bad.seekg(8);char c;bad.get(c);bad.seekp(8);bad.put(char(c^1));bad.close();
        Sync::Receiver reboot;assert(!load(b,compressed,reboot,7,at));assert(load(a,compressed,reboot,7,at));
        assert(!load(a,compressed,reboot,9,at));
        std::ofstream partial(a,std::ios::binary);partial.put('x');partial.close();
        assert(!load(a,compressed,reboot,7,at));
    }
    std::puts("PASS: disk-backed raw and DEFLATE cache fixtures, two generations, torn records and CRC32.");
    const auto nvs=std::string(dir)+"/legacy.nvs", fs=std::string(dir)+"/volume.bin";
    save(nvs,first,true);
    Sync::Receiver upgraded;
    assert(!load(fs,false,upgraded,7,at) && load(nvs,true,upgraded,7,at));
    save(fs,second,false);
    Sync::Receiver restarted;
    assert(load(fs,false,restarted,7,at) && !load(nvs,true,restarted,7,at));
    save(fs,first,false); save(nvs,second,true);
    Sync::Receiver afterFallback;
    assert(load(fs,false,afterFallback,7,at) && load(nvs,true,afterFallback,7,at));
    assert(std::remove(fs.c_str())==0 && std::remove(nvs.c_str())==0);
    std::puts("PASS backend transition: empty SPIFFS recovers NVS, newer packet wins both ways; records removed.");
}
}
