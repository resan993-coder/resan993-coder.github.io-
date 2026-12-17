package ly.pharmacyhub.app;

import com.google.zxing.*;
import com.google.zxing.common.BitMatrix;
import java.nio.ByteBuffer;
import static com.google.zxing.BarcodeFormat.*;

public final class DecoderTest {
    static void check(boolean ok,String label){if(!ok)throw new AssertionError(label);}
    static void image(BarcodeFormat format,String input,String expected,boolean portrait) throws Exception {
        boolean square=format==DATA_MATRIX || format==QR_CODE;
        BitMatrix m=new MultiFormatWriter().encode(input,format,square?240:530,square?240:150);
        int w=portrait?720:1280,h=portrait?1280:720,stride=w+48;
        byte[] pixels=new byte[stride*h];
        java.util.Arrays.fill(pixels,(byte)232);
        for(int j=0;j<m.getHeight();j++) for(int i=0;i<m.getWidth();i++) if(m.get(i,j)){
            int x=portrait?(w-m.getHeight())/2+j:(w-m.getWidth())/2+i;
            int y=portrait?(h+m.getWidth())/2-i:(h-m.getHeight())/2+j;
            pixels[y*stride+x]=13;
        }
        String got=new PackDecoder().read(ByteBuffer.wrap(pixels),w,h,stride,portrait);
        check(expected==null?got==null:expected.equals(got),format+" "+portrait+" expected "+expected+" got "+got);
    }
    public static void main(String[] args)throws Exception{
        for(boolean p:new boolean[]{true,false}){
            image(EAN_13,"4006381333931","4006381333931",p);
            image(EAN_8,"96385074","96385074",p);
            image(UPC_A,"036000291452","036000291452",p);
            image(UPC_E,"04252614","042100005264",p);
            image(CODE_128,"PK-4780","PK-4780",p);
            image(CODE_39,"PACK51","PACK51",p);
            image(ITF,"04006381333931","04006381333931",p);
            image(DATA_MATRIX,"01040063813339311728123110ABC","04006381333931",p);
            image(CODE_128,"\u00f1010400638133393110LOT","04006381333931",p);
            image(QR_CODE,"https://example.org/",null,p);
            image(QR_CODE,"4006381333931","4006381333931",p);
        }
        check(PackDecoder.productCode("\u001d010400638133393017291201",DATA_MATRIX)==null,"bad GTIN");
        check(PackDecoder.productCode("\u001d010400638133393117291201",DATA_MATRIX).equals("04006381333931"),"GS1");
        check(PackDecoder.productCode("]C110ABC",CODE_128)==null,"lot only");
        System.out.println("PASS barcode images, check digits, rotation, padded frames, GS1 extraction, URL rejection");
    }
}
