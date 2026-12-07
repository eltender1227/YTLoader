package org.ytloader.media;

import android.media.MediaCodec;
import android.media.MediaExtractor;
import android.media.MediaFormat;
import android.media.MediaMuxer;

import java.io.BufferedOutputStream;
import java.io.FileOutputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.ShortBuffer;

import de.sciss.jump3r.mp3.BRHist;
import de.sciss.jump3r.mp3.BitStream;
import de.sciss.jump3r.mp3.GainAnalysis;
import de.sciss.jump3r.mp3.GetAudio;
import de.sciss.jump3r.mp3.ID3Tag;
import de.sciss.jump3r.mp3.Lame;
import de.sciss.jump3r.mp3.LameGlobalFlags;
import de.sciss.jump3r.mp3.MPEGMode;
import de.sciss.jump3r.mp3.Parse;
import de.sciss.jump3r.mp3.Presets;
import de.sciss.jump3r.mp3.Quantize;
import de.sciss.jump3r.mp3.QuantizePVT;
import de.sciss.jump3r.mp3.Reservoir;
import de.sciss.jump3r.mp3.Takehiro;
import de.sciss.jump3r.mp3.VBRTag;
import de.sciss.jump3r.mp3.VbrMode;
import de.sciss.jump3r.mp3.Version;
import de.sciss.jump3r.mpg.Common;
import de.sciss.jump3r.mpg.Interface;
import de.sciss.jump3r.mpg.MPGLib;

/**
 * Alternativa a ffmpeg en Android, llamada desde Python con pyjnius.
 * Cada método devuelve "" si todo salió bien, o el texto del error.
 */
public class MediaTools {

    private static final long TIMEOUT_US = 10000;

    private static int findTrack(MediaExtractor ex, String prefix) {
        for (int i = 0; i < ex.getTrackCount(); i++) {
            String mime = ex.getTrackFormat(i).getString(MediaFormat.KEY_MIME);
            if (mime != null && mime.startsWith(prefix)) return i;
        }
        return -1;
    }

    // ------------------------------------------------------------------ unir video + audio
    /** Une una pista de video y una de audio sin volver a codificar (sin pérdida).
     *  Salida .webm (VP9 + Opus, para 1440p/4K) o .mp4 (H.264 + AAC). */
    public static String mux(String videoPath, String audioPath, String outPath) {
        MediaExtractor ve = new MediaExtractor();
        MediaExtractor ae = new MediaExtractor();
        MediaMuxer muxer = null;
        boolean started = false;
        try {
            ve.setDataSource(videoPath);
            ae.setDataSource(audioPath);
            int vt = findTrack(ve, "video/");
            int at = findTrack(ae, "audio/");
            if (vt < 0) return "El archivo de video no tiene pista de video.";
            if (at < 0) return "El archivo de audio no tiene pista de audio.";
            ve.selectTrack(vt);
            ae.selectTrack(at);
            MediaFormat vf = ve.getTrackFormat(vt);
            boolean webm = outPath.toLowerCase().endsWith(".webm");
            muxer = new MediaMuxer(outPath, webm ? MediaMuxer.OutputFormat.MUXER_OUTPUT_WEBM
                                                 : MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
            int vOut = muxer.addTrack(vf);
            int aOut = muxer.addTrack(ae.getTrackFormat(at));
            if (!webm && vf.containsKey(MediaFormat.KEY_ROTATION)) {
                muxer.setOrientationHint(vf.getInteger(MediaFormat.KEY_ROTATION));
            }
            muxer.start();
            started = true;

            ByteBuffer buf = ByteBuffer.allocateDirect(8 * 1024 * 1024);
            MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
            boolean vDone = false, aDone = false;
            // Intercala por marca de tiempo para que el MP4 quede bien ordenado.
            while (!vDone || !aDone) {
                boolean useVideo;
                if (vDone) useVideo = false;
                else if (aDone) useVideo = true;
                else useVideo = ve.getSampleTime() <= ae.getSampleTime();
                MediaExtractor ex = useVideo ? ve : ae;
                buf.clear();
                int size = ex.readSampleData(buf, 0);
                if (size < 0) {
                    if (useVideo) vDone = true; else aDone = true;
                    continue;
                }
                info.offset = 0;
                info.size = size;
                info.presentationTimeUs = ex.getSampleTime();
                info.flags = (ex.getSampleFlags() & MediaExtractor.SAMPLE_FLAG_SYNC) != 0
                        ? MediaCodec.BUFFER_FLAG_KEY_FRAME : 0;
                muxer.writeSampleData(useVideo ? vOut : aOut, buf, info);
                ex.advance();
            }
            muxer.stop();
            started = false;
            return "";
        } catch (Throwable e) {
            return "No se pudo unir video y audio: " + e;
        } finally {
            ve.release();
            ae.release();
            if (muxer != null) {
                try { if (started) muxer.stop(); } catch (Throwable ignored) { }
                try { muxer.release(); } catch (Throwable ignored) { }
            }
        }
    }

    // ------------------------------------------------------------------ convertir a MP3
    private static final class Mp3Encoder {
        final Lame lame = new Lame();
        final LameGlobalFlags gfp;

        Mp3Encoder(int sampleRate, int channels, int kbps) {
            GetAudio gaud = new GetAudio();
            GainAnalysis ga = new GainAnalysis();
            BitStream bs = new BitStream();
            Presets p = new Presets();
            QuantizePVT qupvt = new QuantizePVT();
            Quantize qu = new Quantize();
            VBRTag vbr = new VBRTag();
            Version ver = new Version();
            ID3Tag id3 = new ID3Tag();
            Reservoir rv = new Reservoir();
            Takehiro tak = new Takehiro();
            Parse parse = new Parse();
            new BRHist();
            MPGLib mpg = new MPGLib();
            Interface intf = new Interface();
            Common common = new Common();

            lame.setModules(ga, bs, p, qupvt, qu, vbr, ver, id3, mpg);
            bs.setModules(ga, mpg, ver, vbr);
            id3.setModules(bs, ver);
            p.setModules(lame);
            qu.setModules(bs, rv, qupvt, tak);
            qupvt.setModules(tak, rv, lame.enc.psy);
            rv.setModules(bs);
            tak.setModules(qupvt);
            vbr.setModules(lame, bs, ver);
            gaud.setModules(parse, mpg);
            parse.setModules(ver, id3, p);
            mpg.setModules(intf, common);
            intf.setModules(vbr, common);

            gfp = lame.lame_init();
            gfp.num_channels = channels;
            gfp.in_samplerate = sampleRate;
            gfp.brate = kbps;
            gfp.mode = channels == 1 ? MPEGMode.MONO : MPEGMode.JOINT_STEREO;
            gfp.quality = 5;
            gfp.VBR = VbrMode.vbr_off;
            gfp.write_id3tag_automatic = false;
            gfp.findReplayGain = false;
            id3.id3tag_init(gfp);
            if (lame.lame_init_params(gfp) < 0) {
                throw new IllegalStateException("parámetros de MP3 no válidos");
            }
        }
    }

    /** Decodifica cualquier audio que Android entienda (m4a, opus, webm…) y lo guarda como MP3. */
    public static String toMp3(String inPath, String outPath, int kbps) {
        MediaExtractor ex = new MediaExtractor();
        MediaCodec dec = null;
        OutputStream out = null;
        try {
            ex.setDataSource(inPath);
            int t = findTrack(ex, "audio/");
            if (t < 0) return "El archivo no tiene audio.";
            ex.selectTrack(t);
            MediaFormat fmt = ex.getTrackFormat(t);
            int rate = fmt.getInteger(MediaFormat.KEY_SAMPLE_RATE);
            int srcCh = fmt.getInteger(MediaFormat.KEY_CHANNEL_COUNT);
            dec = MediaCodec.createDecoderByType(fmt.getString(MediaFormat.KEY_MIME));
            dec.configure(fmt, null, null, 0);
            dec.start();
            out = new BufferedOutputStream(new FileOutputStream(outPath), 256 * 1024);

            Mp3Encoder enc = null;
            int[] left = new int[0], right = new int[0];
            byte[] mp3 = new byte[0];
            MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
            boolean inEos = false;
            while (true) {
                if (!inEos) {
                    int ii = dec.dequeueInputBuffer(TIMEOUT_US);
                    if (ii >= 0) {
                        ByteBuffer b = dec.getInputBuffer(ii);
                        int n = ex.readSampleData(b, 0);
                        if (n < 0) {
                            dec.queueInputBuffer(ii, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM);
                            inEos = true;
                        } else {
                            dec.queueInputBuffer(ii, 0, n, ex.getSampleTime(), 0);
                            ex.advance();
                        }
                    }
                }
                int oi = dec.dequeueOutputBuffer(info, TIMEOUT_US);
                if (oi == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                    MediaFormat of = dec.getOutputFormat();
                    rate = of.getInteger(MediaFormat.KEY_SAMPLE_RATE);
                    srcCh = of.getInteger(MediaFormat.KEY_CHANNEL_COUNT);
                } else if (oi >= 0) {
                    if (info.size > 0) {
                        int ch = Math.min(srcCh, 2);
                        if (enc == null) enc = new Mp3Encoder(rate, ch, kbps);
                        ByteBuffer ob = dec.getOutputBuffer(oi);
                        ob.position(info.offset);
                        ob.limit(info.offset + info.size);
                        ShortBuffer sb = ob.slice().order(ByteOrder.nativeOrder()).asShortBuffer();
                        int ns = sb.remaining() / srcCh;
                        if (left.length < ns) {
                            left = new int[ns];
                            right = new int[ns];
                            mp3 = new byte[(int) (1.25 * ns) + 7200];
                        }
                        for (int i = 0; i < ns; i++) {
                            left[i] = sb.get(i * srcCh) << 16;
                            right[i] = srcCh > 1 ? sb.get(i * srcCh + 1) << 16 : left[i];
                        }
                        int w = enc.lame.lame_encode_buffer_int(enc.gfp, left, right, ns, mp3, 0, mp3.length);
                        if (w < 0) return "Error del codificador MP3 (" + w + ").";
                        out.write(mp3, 0, w);
                    }
                    dec.releaseOutputBuffer(oi, false);
                    if ((info.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) break;
                }
            }
            if (enc == null) return "No se obtuvo audio del archivo.";
            byte[] tail = new byte[7200];
            int w = enc.lame.lame_encode_flush(enc.gfp, tail, 0, tail.length);
            if (w > 0) out.write(tail, 0, w);
            enc.lame.lame_close(enc.gfp);
            out.close();
            out = null;
            return "";
        } catch (Throwable e) {
            return "No se pudo convertir a MP3: " + e;
        } finally {
            ex.release();
            if (dec != null) {
                try { dec.stop(); } catch (Throwable ignored) { }
                try { dec.release(); } catch (Throwable ignored) { }
            }
            if (out != null) {
                try { out.close(); } catch (Throwable ignored) { }
            }
        }
    }
}
