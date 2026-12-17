package ly.pharmacyhub.app;

import com.google.zxing.*;
import com.google.zxing.common.HybridBinarizer;
import com.google.zxing.oned.UPCEReader;
import java.nio.ByteBuffer;
import java.util.EnumMap;
import java.util.EnumSet;

/** Offline decoder. Reads only the luminance under the viewfinder. */
final class PackDecoder {
    private final MultiFormatReader reader = new MultiFormatReader();
    private byte[] pixels;
    private int frame;
    PackDecoder() {
        EnumMap<DecodeHintType,Object> hints = new EnumMap<>(DecodeHintType.class);
        hints.put(DecodeHintType.POSSIBLE_FORMATS, EnumSet.of(BarcodeFormat.EAN_13, BarcodeFormat.EAN_8,
                BarcodeFormat.UPC_A, BarcodeFormat.UPC_E, BarcodeFormat.CODE_128, BarcodeFormat.CODE_39,
                BarcodeFormat.ITF, BarcodeFormat.DATA_MATRIX, BarcodeFormat.QR_CODE));
        hints.put(DecodeHintType.ASSUME_GS1, Boolean.TRUE);
        hints.put(DecodeHintType.ALLOWED_LENGTHS, new int[]{14});
        reader.setHints(hints);
    }
    static int guideWidth(int w) { return w * 92 / 100; }
    static int guideHeight(int w, int h) { return Math.min(w * 83 / 100, h * 78 / 100); }

    // ImageFormat.YUV_420_888 guarantees unit pixel stride in plane 0. Account for row padding.
    String read(ByteBuffer y, int width, int height, int stride, boolean sideways) {
        int w = sideways ? height : width, h = sideways ? width : height;
        int rw = guideWidth(w), rh = guideHeight(w,h);
        boolean rotate = sideways != (++frame % 4 == 0);
        int cols = sideways ? rh : rw, rows = sideways ? rw : rh;
        int start = y.position() + (height - rows) / 2 * stride + (width - cols) / 2;
        if (pixels == null || pixels.length != rows * cols) pixels = new byte[rows * cols];
        if (rotate) {
            for (int j=0; j<rows; j++) {
                int base = start+j*stride;
                for (int i=0; i<cols; i++) pixels[i*rows+rows-1-j] = y.get(base+i);
            }
        } else {
            for (int j=0; j<rows; j++) {
                y.position(start+j*stride);
                y.get(pixels,j*cols,cols);
            }
        }
        w = rotate ? rows : cols;
        h = rotate ? cols : rows;
        PlanarYUVLuminanceSource src = new PlanarYUVLuminanceSource(pixels,w,h,0,0,w,h,false);
        try {
            Result result=reader.decodeWithState(new BinaryBitmap(new HybridBinarizer(src)));
            return productCode(result.getText(),result.getBarcodeFormat());
        } catch (ReaderException | IllegalArgumentException e) {
            return null;
        } finally {
            reader.reset();
        }
    }
    static boolean gtin(String digits) {
        if (!digits.matches("(?:[0-9]{8}|[0-9]{12,14})") || digits.matches("0+")) return false;
        int sum=0, weight=1;
        for(int i=digits.length()-1;i>=0;i--,weight=4-weight) sum+=(digits.charAt(i)-'0')*weight;
        return sum%10==0;
    }
    // Never forward URLs or GS1 lot, serial and expiry fields to the WebView.
    static String productCode(String input, BarcodeFormat format) {
        if (input==null || input.length()>1024) return null;
        String s=input;
        if (format==BarcodeFormat.UPC_E) {
            if (!s.matches("[01][0-9]{7}")) return null;
            s=UPCEReader.convertUPCEtoUPCA(s);
        }
        boolean matrix=format==BarcodeFormat.DATA_MATRIX || format==BarcodeFormat.QR_CODE;
        boolean gs1=s.startsWith("]C1") || s.startsWith("]d2") || s.startsWith("]Q3");
        if (gs1) s=s.substring(3);
        if(s.startsWith("\u001d")) { gs1=true; s=s.substring(1); }
        if(s.startsWith("(01)")) { gs1=true; s="01"+s.substring(4); }
        if(gs1 || (matrix && s.startsWith("01") && s.length()>=16)) {
            if(!s.startsWith("01") || s.length()<16) return null;
            String code=s.substring(2,16);
            return gtin(code)?code:null;
        }
        if(matrix) return gtin(s)?s:null;
        if(format==BarcodeFormat.ITF) return s.length()==14 && gtin(s)?s:null;
        if(format==BarcodeFormat.CODE_128 || format==BarcodeFormat.CODE_39)
            return s.matches("[A-Za-z0-9._+/-]{3,80}") && !s.contains("//") ? s:null;
        return gtin(s)?s:null;
    }
}
