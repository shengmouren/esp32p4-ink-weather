// GOOUUU P4 v1.3, 3.7 inch E6 480x720. RAM only.
// Command protocol and palette adapted from OSPTEK's JD7601 example (CC BY 4.0).
// Trust BUSY only if a credible low interval is seen. Allow for a floating input.
#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_timer.h"
#include "esp_attr.h"
#if !CONFIG_APP_BUILD_TYPE_RAM
#error This program must only execute from internal RAM
#endif
enum { BUSY=4, RST=5, CS=22, DC=23, MOSI=21, CLK=20 };
static spi_device_handle_t lcd;
enum { WIDTH=720, HEIGHT=480, STRIDE=WIDTH/2, LINES=8 };
_Static_assert(WIDTH%2==0 && HEIGHT%LINES==0, "incomplete frame");
static DMA_ATTR uint8_t row[STRIDE*LINES];

// Host supplies only the packed page and its CRC in a dedicated RAM segment.
// The image on disk carries a placeholder and can never trigger a refresh.
enum { PAGE_BYTES=STRIDE*HEIGHT };
typedef struct { uint8_t tag[8]; uint32_t crc; uint8_t pixels[PAGE_BYTES]; } page_t;
static volatile const page_t page __attribute__((section(".inkpage"),aligned(16),used)) = {
    .tag={'I','N','K','P','4','V','0','1'}, .crc=0xffffffff,
};
_Static_assert(sizeof(page)==PAGE_BYTES+12, "page format");
static bool valid_page(void){
    uint32_t crc=0xffffffff;
    for(unsigned i=0;i<PAGE_BYTES;i++){
        uint8_t p=page.pixels[i];
        if(!((0x6fU>>(p&15))&1U) || !((0x6fU>>(p>>4))&1U))return false;
        crc^=p;
        for(unsigned bit=0;bit<8;bit++)crc=(crc>>1)^((crc&1)?0xedb88320:0);
    }
    return (crc^0xffffffff)==page.crc;
}
static void render_lines(unsigned start){
    for(unsigned i=0;i<sizeof(row);i++)row[i]=page.pixels[start*STRIDE+i];
}
static inline void ms(unsigned n){vTaskDelay(pdMS_TO_TICKS(n));}
static int busy(void){return gpio_get_level(BUSY);}
static unsigned now(void){return (unsigned)(esp_timer_get_time()/1000);}
static void sample(const char* phase){
    int a=busy();
    gpio_set_pull_mode(BUSY,GPIO_PULLDOWN_ONLY);ms(3);int d=busy();
    gpio_set_pull_mode(BUSY,GPIO_PULLUP_ONLY);ms(3);int u=busy();
    gpio_set_pull_mode(BUSY,GPIO_FLOATING);ms(3);
    printf("BUSY %s raw=%d weak_down=%d weak_up=%d end=%d\n",phase,a,d,u,busy());
}
static int monitor(const char *phase,unsigned minwait,unsigned limit){
    unsigned start=now(),first=0,last=0,hi=0;
    bool low=false;
    while(now()-start<limit){
        unsigned dt=now()-start;
        if(!busy()){
            if(!low){first=dt;low=true;}
            last=dt;hi=0;
        }else if(++hi>=8 && dt>=minwait){
            printf("BUSY %s idle=1 elapsed=%u ms low=%u ms\n",phase,dt,low?last-first+1:0);
            return low?(int)(last-first+1):0;
        }
        ms(1);
    }
    printf("EPD FAIL timeout %s level=%d\n",phase,busy());
    return -1;
}
static void setup_pin(int io,int value){
    ESP_ERROR_CHECK(gpio_set_level(io,value));
    gpio_config_t c={.pin_bit_mask=1ULL<<io,.mode=GPIO_MODE_INPUT_OUTPUT};
    ESP_ERROR_CHECK(gpio_config(&c));
    ESP_ERROR_CHECK(gpio_set_level(io,value));
}
static void tx(bool data,const uint8_t *p,int n){
    gpio_set_level(DC,data);
    spi_transaction_t t={.length=n*8};
    if(n<=4){t.flags=SPI_TRANS_USE_TXDATA;memcpy(t.tx_data,p,n);}
    else t.tx_buffer=p;
    ESP_ERROR_CHECK(spi_device_polling_transmit(lcd,&t));
}
static void cmd(uint8_t v){tx(false,&v,1);}
static void param(uint8_t v){tx(true,&v,1);}
static void sleep_panel(void){cmd(0x07);param(0xa5);ms(30);}
static void inspect_pins(void){
    // Sample only the six signals in this connector, without actively driving.
    const int pins[]={BUSY,CS,DC,RST,MOSI,CLK};
    for(unsigned i=0;i<6;i++){
        const gpio_config_t pin={.pin_bit_mask=1ULL<<pins[i],.mode=GPIO_MODE_INPUT};
        ESP_ERROR_CHECK(gpio_config(&pin));
    }
    ms(40);
    int counts[2][6]={{0}};
    for(int round=0;round<3;round++){
        for(int p=0;p<2;p++){
            for(int i=0;i<6;i++)
                gpio_set_pull_mode(pins[i],p?GPIO_PULLDOWN_ONLY:GPIO_PULLUP_ONLY);
            ms(10);
            for(int i=0;i<6;i++)counts[p][i]+=gpio_get_level(pins[i]);
        }
    }
    for(int i=0;i<6;i++){
        gpio_set_pull_mode(pins[i],GPIO_FLOATING);
        printf("EPD LINE G%d UP=%d DOWN=%d /3\n",pins[i],counts[0][i],counts[1][i]);
    }
    if(counts[0][1]>0)printf("EPD CHECK CS pull-down on G22 not confirmed\n");
}
static void show_page(void){
    inspect_pins();
    const gpio_config_t in={.pin_bit_mask=1ULL<<BUSY,.mode=GPIO_MODE_INPUT};
    ESP_ERROR_CHECK(gpio_config(&in));
    sample("power");
    gpio_set_pull_mode(BUSY,GPIO_PULLUP_ONLY);
    setup_pin(CS,1);setup_pin(DC,1);setup_pin(RST,1);
    ms(15);
    if(!gpio_get_level(CS)||!gpio_get_level(DC)||!gpio_get_level(RST)){
        printf("EPD FAIL control lines CS=%d DC=%d RST=%d\n",gpio_get_level(CS),gpio_get_level(DC),gpio_get_level(RST));return;
    }
    int levels[4];
    for(int i=0;i<4;i++){
        gpio_set_level(RST,i&1);ms(2);levels[i]=busy();ms(i&1?8:18);
    }
    printf("RST low/high/low/high BUSY=%d%d%d%d\n",levels[0],levels[1],levels[2],levels[3]);
    if(monitor("reset",500,3500)<0)return;
    sample("ready");
    // A released BUSY may need bias. Only a full low/high cycle counts as evidence.
    gpio_set_pull_mode(BUSY,GPIO_PULLUP_ONLY);ms(15);
    if(!busy()){printf("EPD FAIL BUSY still low\n");return;}
    spi_bus_config_t b={.mosi_io_num=MOSI,.miso_io_num=-1,.sclk_io_num=CLK,
        .quadwp_io_num=-1,.quadhd_io_num=-1,.max_transfer_sz=sizeof(row)};
    ESP_ERROR_CHECK(spi_bus_initialize(SPI2_HOST,&b,SPI_DMA_CH_AUTO));
    spi_device_interface_config_t d={.clock_speed_hz=2000000,.mode=0,.spics_io_num=CS,
        .queue_size=1,.flags=SPI_DEVICE_NO_DUMMY};
    ESP_ERROR_CHECK(spi_bus_add_device(SPI2_HOST,&d,&lcd));
    ms(10);
    cmd(0xe9);param(1);ms(100);
    cmd(0x10);
    // The E6 can ignore the first payload bytes while preparing its RAM.
    // With an undriven BUSY a high read alone cannot prove readiness.
    if(monitor("RAM",500,3000)<0)return;
    unsigned bytes=0;
    for(unsigned y=0;y<HEIGHT;y+=LINES){
        render_lines(y);
        tx(true,row,sizeof(row));
        bytes+=sizeof(row);
    }
    printf("EPD write %u bytes SPI2 2MHz mode0, ink page\n",bytes);
    cmd(0x04);
    int pon=monitor("power-on",500,60000);
    if(pon<0)return;
    ms(10);
    printf("EPD refreshing one page\n");
    cmd(0x12);param(0);
    int duration=monitor("refresh",300,60000);
    if(duration<0)return;
    if(duration<500){
        printf("EPD NO BUSY ACK yet, allowing full 60s for a possible unreported refresh\n");
        int late=monitor("guard",60000,63000);
        if(late<0)return;
        if(late>duration)duration=late;
    }
    cmd(0x02);param(0);
    if(monitor("power-off",300,60000)<0)return;
    ms(20);sleep_panel();
    if(duration<500)printf("EPD UNCONFIRMED no BUSY cycle. Sleep sent. Inspect displayed frame.\n");
    else printf("EPD BUSY VERIFIED %u ms. Sleep sent. Check panel.\n",(unsigned)duration);
}
void app_main(void){
    setvbuf(stdout,NULL,_IONBF,0);
    ms(250);
    printf("EPD P4 RAM Ink v1.2 BUSY4 RST5 CS22 DC23 SDA21 CLK20\n");
    if(valid_page()){
        printf("EPD FRAME OK 172800\n");
        show_page();
    }else printf("EPD FAIL frame CRC or palette\n");
    printf("EPD END\n");
}
