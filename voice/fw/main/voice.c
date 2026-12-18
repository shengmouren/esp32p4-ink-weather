// INMP441 to USB-UART. PCM is sent only while the host supplies a heartbeat.
// OSPTEK JD7601 command timing adapted under CC BY 4.0. See ../../LICENSE-OSPTEK.txt.
#include "driver/spi_master.h"
#include "esp_timer.h"
#include "esp_attr.h"
#include <stdio.h>
#include <stdint.h>
#include <stddef.h>
#include "driver/gpio.h"
#include "driver/i2s_std.h"
#include "driver/uart.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_err.h"
#include "esp_rom_crc.h"
#if !CONFIG_APP_BUILD_TYPE_RAM
#error Volatile boot only
#endif
enum { N=320, RATE=16000, PORT=UART_NUM_0 };
static int32_t samples[2*N];
typedef struct {
    uint8_t tag[4];
    uint32_t index;
    int16_t pcm[N];
    uint32_t crc;
} packet_t;
static packet_t packet={.tag={'I','N','K','A'}};
_Static_assert(sizeof(packet_t)==652,"transport size");
enum { BUSY=4, RST=5, CS=22, DC=23, MOSI=21, CLK=20 };
static spi_device_handle_t lcd;
enum { WIDTH=720, HEIGHT=480, STRIDE=WIDTH/2, LINES=8 };
_Static_assert(WIDTH%2==0 && HEIGHT%LINES==0, "incomplete frame");
static DMA_ATTR uint8_t row[STRIDE*LINES];

enum { PAGE_BYTES=STRIDE*HEIGHT };
static uint8_t raster[PAGE_BYTES] __attribute__((section(".voiceimg"),aligned(16)));
static volatile uint8_t phase,job;
static volatile bool streaming=true, mute=false;
static volatile uint32_t pulse_ms;
static TaskHandle_t draw_handle;
static bool valid_page(uint32_t crc){
    if(esp_rom_crc32_le(0,raster,PAGE_BYTES)!=crc)return false;
    for(unsigned i=0;i<PAGE_BYTES;i++){
        uint8_t p=raster[i];
        if(!((0x6fU>>(p&15))&1U) || !((0x6fU>>(p>>4))&1U))return false;
    }
    return true;
}
static void render_lines(unsigned start){
    for(unsigned i=0;i<sizeof(row);i++)row[i]=raster[start*STRIDE+i];
}
static inline void ms(unsigned n){vTaskDelay(pdMS_TO_TICKS(n));}
static int busy(void){return gpio_get_level(BUSY);}
static unsigned now(void){return (unsigned)(esp_timer_get_time()/1000);}
static int monitor(const char *name,unsigned minwait,unsigned limit){
    unsigned begin=now(),hi=0,low=0;
    (void)name;
    do{
        if(!busy()){low++;hi=0;}
        else if(++hi>=8 && now()-begin>=minwait)return low;
        ms(1);
    }while(now()-begin<limit);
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
static void show_page(void){

    const gpio_config_t in={.pin_bit_mask=1ULL<<BUSY,.mode=GPIO_MODE_INPUT};
    ESP_ERROR_CHECK(gpio_config(&in));

    gpio_set_pull_mode(BUSY,GPIO_PULLUP_ONLY);
    setup_pin(CS,1);setup_pin(DC,1);setup_pin(RST,1);
    ms(15);
    if(!gpio_get_level(CS)||!gpio_get_level(DC)||!gpio_get_level(RST)){
        return;
    }
    for(int i=0;i<4;i++){gpio_set_level(RST,i&1);ms(i&1?10:20);}
    if(monitor("reset",500,3500)<0)return;

    // A released BUSY may need bias. Only a full low/high cycle counts as evidence.
    gpio_set_pull_mode(BUSY,GPIO_PULLUP_ONLY);ms(15);
    if(!busy()){return;}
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

    for(unsigned y=0;y<HEIGHT;y+=LINES){
        render_lines(y);
        tx(true,row,sizeof(row));

    }

    cmd(0x04);
    int pon=monitor("power-on",500,60000);
    if(pon<0)return;
    ms(10);

    cmd(0x12);param(0);phase=3;
    int duration=monitor("refresh",300,60000);
    if(duration<0)return;
    if(duration<500){

        int late=monitor("guard",60000,63000);
        if(late<0)return;
        if(late>duration)duration=late;
    }
    cmd(0x02);param(0);
    if(monitor("power-off",300,60000)<0)return;
    ms(20);sleep_panel();
    phase=(duration>=500)?5:4;
}

static void draw(void *arg){
    while(true){
        ulTaskNotifyTake(pdTRUE,portMAX_DELAY);
        show_page();
        if(lcd){
            spi_bus_remove_device(lcd);
            lcd=NULL;
            spi_bus_free(SPI2_HOST);
        }
        if(phase==2||phase==3)phase=6;
    }
}
// PC writes V as heartbeat, Q to mute, or P4WX + 1-byte id + CRC32 + 172800 bytes.
// Subsequent pages may start only after a completion status from this firmware.
static void receive(void *arg){
    uint8_t x,h[8];
    while(true){
        if(uart_read_bytes(PORT,&x,1,pdMS_TO_TICKS(500))!=1)continue;
        if(x=='Q'){streaming=false;continue;}
        if(x=='M'){mute=true;continue;}
        if(x=='V'){pulse_ms=now();continue;}
        if(x!='P'||uart_read_bytes(PORT,h,sizeof(h),pdMS_TO_TICKS(2000))!=sizeof(h))continue;
        if(h[0]!='4'||h[1]!='W'||h[2]!='X'||phase==2||phase==3)continue;
        phase=1; job=h[3];
        uint32_t crc=(uint32_t)h[4]|((uint32_t)h[5]<<8)|((uint32_t)h[6]<<16)|((uint32_t)h[7]<<24);
        int n=uart_read_bytes(PORT,raster,PAGE_BYTES,pdMS_TO_TICKS(5500));
        pulse_ms=now();
        if(n!=PAGE_BYTES||!valid_page(crc)){phase=7;continue;}
        phase=2;
        xTaskNotifyGive(draw_handle);
    }
}
void app_main(void){
    vTaskDelay(pdMS_TO_TICKS(400));
    i2s_chan_handle_t rx;
    i2s_chan_config_t cfg=I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0,I2S_ROLE_MASTER);
    cfg.dma_desc_num=5;
    cfg.dma_frame_num=N;
    ESP_ERROR_CHECK(i2s_new_channel(&cfg,NULL,&rx));
    i2s_std_config_t fmt={
        .clk_cfg=I2S_STD_CLK_DEFAULT_CONFIG(RATE),
        .slot_cfg=I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT,I2S_SLOT_MODE_STEREO),
        .gpio_cfg={.mclk=I2S_GPIO_UNUSED,.bclk=GPIO_NUM_33,.ws=GPIO_NUM_32,.dout=I2S_GPIO_UNUSED,.din=GPIO_NUM_31}
    };
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(rx,&fmt));
    ESP_ERROR_CHECK(gpio_set_pull_mode(GPIO_NUM_31,GPIO_PULLDOWN_ONLY));
    ESP_ERROR_CHECK(uart_driver_install(PORT,16384,2048,0,NULL,0));
    ESP_ERROR_CHECK(uart_set_baudrate(PORT,921600));
    uart_write_bytes(PORT,"INKVOICE2\n",10);
    uint8_t cmd=0;
    if(uart_read_bytes(PORT,&cmd,1,pdMS_TO_TICKS(4000))!=1||cmd!='V')return;
    pulse_ms=now();
    if(xTaskCreate(draw,"draw",5120,NULL,4,&draw_handle)!=pdPASS)return;
    if(xTaskCreate(receive,"receive",4096,NULL,8,NULL)!=pdPASS)return;
    vTaskPrioritySet(NULL,7);
    unsigned seq=0,skip=12;
    bool enabled=true;
    ESP_ERROR_CHECK(i2s_channel_enable(rx));
    while(streaming && (phase==1 || now()-pulse_ms<6500)){
        if(mute){
            if(enabled){
                i2s_channel_disable(rx);enabled=false;
                for(unsigned i=0;i<N;i++)packet.pcm[i]=0;
            }
            ms(80);
        }else{
            size_t read=0;
            if(i2s_channel_read(rx,samples,sizeof(samples),&read,250)!=ESP_OK || read!=sizeof(samples))break;
            if(skip){skip--;continue;}
            for(unsigned i=0;i<N;i++)packet.pcm[i]=(int16_t)(samples[i*2]>>16);
        }
        packet.index=((uint32_t)phase<<24)|((uint32_t)job<<16)|(seq++ & 0xffffU);
        packet.crc=esp_rom_crc32_le(0,(const uint8_t *)&packet,offsetof(packet_t,crc));
        if(uart_write_bytes(PORT,&packet,sizeof(packet))!=(int)sizeof(packet))break;

    }
    if(enabled)i2s_channel_disable(rx);
    i2s_del_channel(rx);
    gpio_reset_pin(33);gpio_reset_pin(32);gpio_reset_pin(31);
}
