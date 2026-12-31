import org.objectweb.asm.*;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.nio.file.*;
import java.security.ProtectionDomain;

/**
 * Test harness only (not part of the mod): does what the two mixins do, for running the bot in a plain
 * BTA client without a mod loader, plus a trigger file so a test script can start a macro.
 */
public class TestAgent {
	public static void premain(String args, Instrumentation inst) {
		inst.addTransformer(new ClassFileTransformer() {
			public byte[] transform(ClassLoader l, String name, Class<?> c, ProtectionDomain d, byte[] b) {
				if ("net/minecraft/client/Minecraft".equals(name)) return patch(b, "runTick", "()V", true, "onTick", "(Lnet/minecraft/client/Minecraft;)V");
				if ("net/minecraft/client/input/PlayerInput".equals(name)) return patch(b, "tick", "(Lnet/minecraft/core/entity/player/Player;)V", false, "onInput", "(Lnet/minecraft/client/input/PlayerInput;)V");
				return null;
			}
		});
		if (args != null) {
			Thread t = new Thread(() -> watch(Paths.get(args)), "trigger");
			t.setDaemon(true); t.start();
		}
	}

	static byte[] patch(byte[] b, String method, String desc, boolean head, String hook, String hookDesc) {
		ClassReader r = new ClassReader(b);
		ClassWriter w = new ClassWriter(r, ClassWriter.COMPUTE_MAXS);
		r.accept(new ClassVisitor(Opcodes.ASM9, w) {
			public MethodVisitor visitMethod(int acc, String n, String ds, String sig, String[] ex) {
				MethodVisitor mv = super.visitMethod(acc, n, ds, sig, ex);
				if (!n.equals(method) || !ds.equals(desc)) return mv;
				return new MethodVisitor(Opcodes.ASM9, mv) {
					void call() {
						super.visitFieldInsn(Opcodes.GETSTATIC, "btamacro/Bot", "INSTANCE", "Lbtamacro/Bot;");
						super.visitVarInsn(Opcodes.ALOAD, 0);
						super.visitMethodInsn(Opcodes.INVOKEVIRTUAL, "btamacro/Bot", hook, hookDesc, false);
					}
					public void visitCode() { super.visitCode(); if (head) call(); }
					public void visitInsn(int op) { if (!head && op == Opcodes.RETURN) call(); super.visitInsn(op); }
				};
			}
		}, 0);
		System.out.println("[test-agent] hooked " + method + " in " + r.getClassName());
		return w.toByteArray();
	}

	static void watch(Path p) {
		while (true) {
			try {
				Thread.sleep(500);
				if (!Files.exists(p)) continue;
				String cmd = new String(Files.readAllBytes(p)).trim();
				Files.delete(p);
				System.out.println("[test-agent] trigger: " + cmd);
				Class<?> bot = Class.forName("btamacro.Bot");
				Object inst = bot.getField("INSTANCE").get(null);
				Class<?> mode = Class.forName("btamacro.Planner$Mode");
				switch (cmd) {
					case "baskets": bot.getMethod("baskets").invoke(inst); break;
					case "stop": bot.getMethod("stop", String.class).invoke(inst, "test stop"); break;
					default: bot.getMethod("smelt", mode).invoke(inst, Enum.valueOf((Class) mode, cmd.toUpperCase())); break;
				}
			} catch (Throwable e) { e.printStackTrace(); }
		}
	}
}
