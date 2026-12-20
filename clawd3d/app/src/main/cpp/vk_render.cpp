// Motor Vulkan de Clawd: renderiza las mismas cajas que los motores OpenGL ES y Software.
#include <jni.h>
#include <android/native_window_jni.h>
#include <android/log.h>
#include <vulkan/vulkan.h>
#include <cmath>
#include <cstring>
#include <string>
#include <vector>
#include <algorithm>
#include "shaders.h"

#define LOG(...) __android_log_print(ANDROID_LOG_INFO, "ClawdVK", __VA_ARGS__)

namespace {

struct Mat { float m[16]; };

Mat identity() { Mat r{}; r.m[0] = r.m[5] = r.m[10] = r.m[15] = 1.f; return r; }

Mat mul(const Mat& a, const Mat& b) {          // columnas: out = a * b
    Mat r{};
    for (int c = 0; c < 4; c++)
        for (int row = 0; row < 4; row++) {
            float s = 0;
            for (int k = 0; k < 4; k++) s += a.m[k * 4 + row] * b.m[c * 4 + k];
            r.m[c * 4 + row] = s;
        }
    return r;
}
Mat translate(float x, float y, float z) { Mat r = identity(); r.m[12] = x; r.m[13] = y; r.m[14] = z; return r; }
Mat scale(float x, float y, float z) { Mat r = identity(); r.m[0] = x; r.m[5] = y; r.m[10] = z; return r; }
Mat rotX(float deg) {
    float a = deg * 3.14159265f / 180.f, c = std::cos(a), s = std::sin(a);
    Mat r = identity(); r.m[5] = c; r.m[6] = s; r.m[9] = -s; r.m[10] = c; return r;
}
Mat rotY(float deg) {
    float a = deg * 3.14159265f / 180.f, c = std::cos(a), s = std::sin(a);
    Mat r = identity(); r.m[0] = c; r.m[2] = -s; r.m[8] = s; r.m[10] = c; return r;
}
Mat perspective(float fovDeg, float aspect, float zn, float zf) {   // Vulkan: z en 0..1, y hacia abajo
    float f = 1.f / std::tan(fovDeg * 3.14159265f / 360.f);
    Mat r{};
    r.m[0] = f / aspect; r.m[5] = -f;
    r.m[10] = zf / (zn - zf); r.m[11] = -1.f; r.m[14] = zf * zn / (zn - zf);
    return r;
}

const float SPACING = 2.6f;
int cols(int n) { return (int) std::ceil(std::sqrt((float) n)); }
int rows(int n) { return (n + cols(n) - 1) / cols(n); }
float camZ(int n, float aspect) {
    float t = std::tan(22.5f * 3.14159265f / 180.f);
    float byH = rows(n) * SPACING / (2.f * t);
    float byW = cols(n) * SPACING / (2.f * t * aspect);
    return std::max(byH, byW) * 1.1f + 2.f;
}

struct G {
    ANativeWindow* win = nullptr;
    VkInstance inst = VK_NULL_HANDLE;
    VkSurfaceKHR surf = VK_NULL_HANDLE;
    VkPhysicalDevice pd = VK_NULL_HANDLE;
    VkDevice dev = VK_NULL_HANDLE;
    uint32_t qf = 0;
    VkQueue q = VK_NULL_HANDLE;
    VkSwapchainKHR sc = VK_NULL_HANDLE;
    VkFormat fmt = VK_FORMAT_UNDEFINED;
    VkExtent2D ext{};
    std::vector<VkImage> imgs;
    std::vector<VkImageView> views;
    std::vector<VkFramebuffer> fbs;
    std::vector<VkSemaphore> semRen;
    VkImage dImg = VK_NULL_HANDLE;
    VkDeviceMemory dMem = VK_NULL_HANDLE;
    VkImageView dView = VK_NULL_HANDLE;
    VkRenderPass rp = VK_NULL_HANDLE;
    VkPipelineLayout pl = VK_NULL_HANDLE;
    VkPipeline pipe = VK_NULL_HANDLE;
    VkBuffer vb = VK_NULL_HANDLE;
    VkDeviceMemory vbMem = VK_NULL_HANDLE;
    VkCommandPool pool = VK_NULL_HANDLE;
    VkCommandBuffer cb = VK_NULL_HANDLE;
    VkSemaphore semAcq = VK_NULL_HANDLE;
    VkFence fence = VK_NULL_HANDLE;
    std::vector<float> boxes;   // 9 floats por caja
} g;

std::string vkErr(const char* what, VkResult r) { return std::string(what) + " (VkResult " + std::to_string((int) r) + ")"; }

uint32_t memType(uint32_t bits, VkMemoryPropertyFlags want) {
    VkPhysicalDeviceMemoryProperties mp;
    vkGetPhysicalDeviceMemoryProperties(g.pd, &mp);
    for (uint32_t i = 0; i < mp.memoryTypeCount; i++)
        if ((bits & (1u << i)) && (mp.memoryTypes[i].propertyFlags & want) == want) return i;
    return 0xFFFFFFFFu;
}

void destroySwapchain() {
    if (!g.dev) return;
    vkDeviceWaitIdle(g.dev);
    for (auto f : g.fbs) vkDestroyFramebuffer(g.dev, f, nullptr);
    g.fbs.clear();
    for (auto v : g.views) vkDestroyImageView(g.dev, v, nullptr);
    g.views.clear();
    for (auto s : g.semRen) vkDestroySemaphore(g.dev, s, nullptr);
    g.semRen.clear();
    if (g.dView) vkDestroyImageView(g.dev, g.dView, nullptr);
    if (g.dImg) vkDestroyImage(g.dev, g.dImg, nullptr);
    if (g.dMem) vkFreeMemory(g.dev, g.dMem, nullptr);
    g.dView = VK_NULL_HANDLE; g.dImg = VK_NULL_HANDLE; g.dMem = VK_NULL_HANDLE;
    if (g.sc) vkDestroySwapchainKHR(g.dev, g.sc, nullptr);
    g.sc = VK_NULL_HANDLE;
}

std::string createSwapchain() {
    VkSurfaceCapabilitiesKHR caps;
    VkResult r = vkGetPhysicalDeviceSurfaceCapabilitiesKHR(g.pd, g.surf, &caps);
    if (r != VK_SUCCESS) return vkErr("capabilities", r);
    VkExtent2D e = caps.currentExtent;
    if (e.width == 0xFFFFFFFFu) { e.width = ANativeWindow_getWidth(g.win); e.height = ANativeWindow_getHeight(g.win); }
    if (e.width == 0 || e.height == 0) return "superficie de tamano 0";
    g.ext = e;

    uint32_t nf = 0;
    vkGetPhysicalDeviceSurfaceFormatsKHR(g.pd, g.surf, &nf, nullptr);
    std::vector<VkSurfaceFormatKHR> fmts(nf);
    vkGetPhysicalDeviceSurfaceFormatsKHR(g.pd, g.surf, &nf, fmts.data());
    if (nf == 0) return "sin formatos de superficie";
    VkSurfaceFormatKHR pick = fmts[0];
    for (auto& f : fmts)
        if ((f.format == VK_FORMAT_R8G8B8A8_UNORM || f.format == VK_FORMAT_B8G8R8A8_UNORM) &&
            f.colorSpace == VK_COLOR_SPACE_SRGB_NONLINEAR_KHR) { pick = f; break; }
    if (g.fmt != VK_FORMAT_UNDEFINED && g.fmt != pick.format) return "cambio de formato";
    g.fmt = pick.format;

    VkCompositeAlphaFlagBitsKHR alpha = (caps.supportedCompositeAlpha & VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR)
        ? VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR : VK_COMPOSITE_ALPHA_INHERIT_BIT_KHR;
    uint32_t count = caps.minImageCount + 1;
    if (caps.maxImageCount > 0 && count > caps.maxImageCount) count = caps.maxImageCount;

    VkSwapchainCreateInfoKHR sci{VK_STRUCTURE_TYPE_SWAPCHAIN_CREATE_INFO_KHR};
    sci.surface = g.surf;
    sci.minImageCount = count;
    sci.imageFormat = pick.format;
    sci.imageColorSpace = pick.colorSpace;
    sci.imageExtent = e;
    sci.imageArrayLayers = 1;
    sci.imageUsage = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT;
    sci.imageSharingMode = VK_SHARING_MODE_EXCLUSIVE;
    sci.preTransform = caps.currentTransform;
    sci.compositeAlpha = alpha;
    sci.presentMode = VK_PRESENT_MODE_FIFO_KHR;
    sci.clipped = VK_TRUE;
    r = vkCreateSwapchainKHR(g.dev, &sci, nullptr, &g.sc);
    if (r != VK_SUCCESS) return vkErr("vkCreateSwapchainKHR", r);

    uint32_t ni = 0;
    vkGetSwapchainImagesKHR(g.dev, g.sc, &ni, nullptr);
    g.imgs.resize(ni);
    vkGetSwapchainImagesKHR(g.dev, g.sc, &ni, g.imgs.data());

    // profundidad
    VkImageCreateInfo ici{VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO};
    ici.imageType = VK_IMAGE_TYPE_2D;
    ici.format = VK_FORMAT_D16_UNORM;
    ici.extent = {e.width, e.height, 1};
    ici.mipLevels = 1; ici.arrayLayers = 1;
    ici.samples = VK_SAMPLE_COUNT_1_BIT;
    ici.tiling = VK_IMAGE_TILING_OPTIMAL;
    ici.usage = VK_IMAGE_USAGE_DEPTH_STENCIL_ATTACHMENT_BIT;
    ici.sharingMode = VK_SHARING_MODE_EXCLUSIVE;
    ici.initialLayout = VK_IMAGE_LAYOUT_UNDEFINED;
    r = vkCreateImage(g.dev, &ici, nullptr, &g.dImg);
    if (r != VK_SUCCESS) return vkErr("depth image", r);
    VkMemoryRequirements mr;
    vkGetImageMemoryRequirements(g.dev, g.dImg, &mr);
    VkMemoryAllocateInfo mai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
    mai.allocationSize = mr.size;
    mai.memoryTypeIndex = memType(mr.memoryTypeBits, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT);
    if (mai.memoryTypeIndex == 0xFFFFFFFFu) return "sin memoria para profundidad";
    r = vkAllocateMemory(g.dev, &mai, nullptr, &g.dMem);
    if (r != VK_SUCCESS) return vkErr("depth memory", r);
    vkBindImageMemory(g.dev, g.dImg, g.dMem, 0);
    VkImageViewCreateInfo dv{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
    dv.image = g.dImg; dv.viewType = VK_IMAGE_VIEW_TYPE_2D; dv.format = VK_FORMAT_D16_UNORM;
    dv.subresourceRange = {VK_IMAGE_ASPECT_DEPTH_BIT, 0, 1, 0, 1};
    r = vkCreateImageView(g.dev, &dv, nullptr, &g.dView);
    if (r != VK_SUCCESS) return vkErr("depth view", r);

    if (!g.rp) {
        VkAttachmentDescription at[2]{};
        at[0].format = g.fmt; at[0].samples = VK_SAMPLE_COUNT_1_BIT;
        at[0].loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR; at[0].storeOp = VK_ATTACHMENT_STORE_OP_STORE;
        at[0].stencilLoadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE; at[0].stencilStoreOp = VK_ATTACHMENT_STORE_OP_DONT_CARE;
        at[0].initialLayout = VK_IMAGE_LAYOUT_UNDEFINED; at[0].finalLayout = VK_IMAGE_LAYOUT_PRESENT_SRC_KHR;
        at[1].format = VK_FORMAT_D16_UNORM; at[1].samples = VK_SAMPLE_COUNT_1_BIT;
        at[1].loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR; at[1].storeOp = VK_ATTACHMENT_STORE_OP_DONT_CARE;
        at[1].stencilLoadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE; at[1].stencilStoreOp = VK_ATTACHMENT_STORE_OP_DONT_CARE;
        at[1].initialLayout = VK_IMAGE_LAYOUT_UNDEFINED; at[1].finalLayout = VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL;
        VkAttachmentReference cr{0, VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL};
        VkAttachmentReference dr{1, VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL};
        VkSubpassDescription sp{};
        sp.pipelineBindPoint = VK_PIPELINE_BIND_POINT_GRAPHICS;
        sp.colorAttachmentCount = 1; sp.pColorAttachments = &cr; sp.pDepthStencilAttachment = &dr;
        VkSubpassDependency dep{};
        dep.srcSubpass = VK_SUBPASS_EXTERNAL; dep.dstSubpass = 0;
        dep.srcStageMask = VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT | VK_PIPELINE_STAGE_EARLY_FRAGMENT_TESTS_BIT;
        dep.dstStageMask = dep.srcStageMask;
        dep.srcAccessMask = 0;
        dep.dstAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT | VK_ACCESS_DEPTH_STENCIL_ATTACHMENT_WRITE_BIT;
        VkRenderPassCreateInfo rpi{VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO};
        rpi.attachmentCount = 2; rpi.pAttachments = at;
        rpi.subpassCount = 1; rpi.pSubpasses = &sp;
        rpi.dependencyCount = 1; rpi.pDependencies = &dep;
        r = vkCreateRenderPass(g.dev, &rpi, nullptr, &g.rp);
        if (r != VK_SUCCESS) return vkErr("vkCreateRenderPass", r);
    }

    g.views.resize(ni); g.fbs.resize(ni); g.semRen.resize(ni);
    for (uint32_t i = 0; i < ni; i++) {
        VkImageViewCreateInfo iv{VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO};
        iv.image = g.imgs[i]; iv.viewType = VK_IMAGE_VIEW_TYPE_2D; iv.format = g.fmt;
        iv.subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1};
        r = vkCreateImageView(g.dev, &iv, nullptr, &g.views[i]);
        if (r != VK_SUCCESS) return vkErr("color view", r);
        VkImageView att[2] = {g.views[i], g.dView};
        VkFramebufferCreateInfo fi{VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO};
        fi.renderPass = g.rp; fi.attachmentCount = 2; fi.pAttachments = att;
        fi.width = e.width; fi.height = e.height; fi.layers = 1;
        r = vkCreateFramebuffer(g.dev, &fi, nullptr, &g.fbs[i]);
        if (r != VK_SUCCESS) return vkErr("framebuffer", r);
        VkSemaphoreCreateInfo si{VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO};
        r = vkCreateSemaphore(g.dev, &si, nullptr, &g.semRen[i]);
        if (r != VK_SUCCESS) return vkErr("semaphore", r);
    }
    return "";
}

void destroyAll() {
    if (g.dev) {
        vkDeviceWaitIdle(g.dev);
        destroySwapchain();
        if (g.fence) vkDestroyFence(g.dev, g.fence, nullptr);
        if (g.semAcq) vkDestroySemaphore(g.dev, g.semAcq, nullptr);
        if (g.pool) vkDestroyCommandPool(g.dev, g.pool, nullptr);
        if (g.vb) vkDestroyBuffer(g.dev, g.vb, nullptr);
        if (g.vbMem) vkFreeMemory(g.dev, g.vbMem, nullptr);
        if (g.pipe) vkDestroyPipeline(g.dev, g.pipe, nullptr);
        if (g.pl) vkDestroyPipelineLayout(g.dev, g.pl, nullptr);
        if (g.rp) vkDestroyRenderPass(g.dev, g.rp, nullptr);
        vkDestroyDevice(g.dev, nullptr);
    }
    if (g.inst) {
        if (g.surf) vkDestroySurfaceKHR(g.inst, g.surf, nullptr);
        vkDestroyInstance(g.inst, nullptr);
    }
    if (g.win) ANativeWindow_release(g.win);
    g = G();
}

std::string init(JNIEnv* env, jobject surface, jfloatArray boxes, std::string& deviceName) {
    jsize nb = env->GetArrayLength(boxes);
    g.boxes.resize(nb);
    env->GetFloatArrayRegion(boxes, 0, nb, g.boxes.data());
    g.win = ANativeWindow_fromSurface(env, surface);
    if (!g.win) return "ANativeWindow_fromSurface fallo";

    VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
    app.pApplicationName = "Clawd3D"; app.apiVersion = VK_API_VERSION_1_0;
    const char* iext[] = {"VK_KHR_surface", "VK_KHR_android_surface"};
    VkInstanceCreateInfo ii{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
    ii.pApplicationInfo = &app; ii.enabledExtensionCount = 2; ii.ppEnabledExtensionNames = iext;
    VkResult r = vkCreateInstance(&ii, nullptr, &g.inst);
    if (r != VK_SUCCESS) return vkErr("vkCreateInstance", r);

    VkAndroidSurfaceCreateInfoKHR asi{VK_STRUCTURE_TYPE_ANDROID_SURFACE_CREATE_INFO_KHR};
    asi.window = g.win;
    r = vkCreateAndroidSurfaceKHR(g.inst, &asi, nullptr, &g.surf);
    if (r != VK_SUCCESS) return vkErr("vkCreateAndroidSurfaceKHR", r);

    uint32_t np = 0;
    vkEnumeratePhysicalDevices(g.inst, &np, nullptr);
    if (np == 0) return "sin dispositivos Vulkan";
    std::vector<VkPhysicalDevice> pds(np);
    vkEnumeratePhysicalDevices(g.inst, &np, pds.data());
    bool found = false;
    for (auto pd : pds) {
        uint32_t nq = 0;
        vkGetPhysicalDeviceQueueFamilyProperties(pd, &nq, nullptr);
        std::vector<VkQueueFamilyProperties> qs(nq);
        vkGetPhysicalDeviceQueueFamilyProperties(pd, &nq, qs.data());
        for (uint32_t i = 0; i < nq; i++) {
            VkBool32 sup = VK_FALSE;
            vkGetPhysicalDeviceSurfaceSupportKHR(pd, i, g.surf, &sup);
            if ((qs[i].queueFlags & VK_QUEUE_GRAPHICS_BIT) && sup) { g.pd = pd; g.qf = i; found = true; break; }
        }
        if (found) break;
    }
    if (!found) return "sin cola grafica compatible";
    VkPhysicalDeviceProperties props;
    vkGetPhysicalDeviceProperties(g.pd, &props);
    deviceName = props.deviceName;

    float prio = 1.f;
    VkDeviceQueueCreateInfo qi{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
    qi.queueFamilyIndex = g.qf; qi.queueCount = 1; qi.pQueuePriorities = &prio;
    const char* dext[] = {"VK_KHR_swapchain"};
    VkDeviceCreateInfo di{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
    di.queueCreateInfoCount = 1; di.pQueueCreateInfos = &qi;
    di.enabledExtensionCount = 1; di.ppEnabledExtensionNames = dext;
    r = vkCreateDevice(g.pd, &di, nullptr, &g.dev);
    if (r != VK_SUCCESS) return vkErr("vkCreateDevice", r);
    vkGetDeviceQueue(g.dev, g.qf, 0, &g.q);

    std::string e = createSwapchain();
    if (!e.empty()) return e;

    // pipeline
    VkShaderModule vs, fs;
    VkShaderModuleCreateInfo smi{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
    smi.codeSize = kVertSize; smi.pCode = kVert;
    r = vkCreateShaderModule(g.dev, &smi, nullptr, &vs);
    if (r != VK_SUCCESS) return vkErr("vertex shader", r);
    smi.codeSize = kFragSize; smi.pCode = kFrag;
    r = vkCreateShaderModule(g.dev, &smi, nullptr, &fs);
    if (r != VK_SUCCESS) return vkErr("fragment shader", r);
    VkPipelineShaderStageCreateInfo st[2]{};
    st[0].sType = st[1].sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO;
    st[0].stage = VK_SHADER_STAGE_VERTEX_BIT; st[0].module = vs; st[0].pName = "main";
    st[1].stage = VK_SHADER_STAGE_FRAGMENT_BIT; st[1].module = fs; st[1].pName = "main";
    VkVertexInputBindingDescription bd{0, 24, VK_VERTEX_INPUT_RATE_VERTEX};
    VkVertexInputAttributeDescription ad[2] = {{0, 0, VK_FORMAT_R32G32B32_SFLOAT, 0}, {1, 0, VK_FORMAT_R32G32B32_SFLOAT, 12}};
    VkPipelineVertexInputStateCreateInfo vi{VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO};
    vi.vertexBindingDescriptionCount = 1; vi.pVertexBindingDescriptions = &bd;
    vi.vertexAttributeDescriptionCount = 2; vi.pVertexAttributeDescriptions = ad;
    VkPipelineInputAssemblyStateCreateInfo ia{VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO};
    ia.topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST;
    VkPipelineViewportStateCreateInfo vp{VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO};
    vp.viewportCount = 1; vp.scissorCount = 1;
    VkPipelineRasterizationStateCreateInfo rs{VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO};
    rs.polygonMode = VK_POLYGON_MODE_FILL; rs.cullMode = VK_CULL_MODE_NONE;
    rs.frontFace = VK_FRONT_FACE_COUNTER_CLOCKWISE; rs.lineWidth = 1.f;
    VkPipelineMultisampleStateCreateInfo ms{VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO};
    ms.rasterizationSamples = VK_SAMPLE_COUNT_1_BIT;
    VkPipelineDepthStencilStateCreateInfo ds{VK_STRUCTURE_TYPE_PIPELINE_DEPTH_STENCIL_STATE_CREATE_INFO};
    ds.depthTestEnable = VK_TRUE; ds.depthWriteEnable = VK_TRUE; ds.depthCompareOp = VK_COMPARE_OP_LESS;
    VkPipelineColorBlendAttachmentState cba{};
    cba.colorWriteMask = VK_COLOR_COMPONENT_R_BIT | VK_COLOR_COMPONENT_G_BIT | VK_COLOR_COMPONENT_B_BIT | VK_COLOR_COMPONENT_A_BIT;
    VkPipelineColorBlendStateCreateInfo cbs{VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO};
    cbs.attachmentCount = 1; cbs.pAttachments = &cba;
    VkDynamicState dyn[2] = {VK_DYNAMIC_STATE_VIEWPORT, VK_DYNAMIC_STATE_SCISSOR};
    VkPipelineDynamicStateCreateInfo dys{VK_STRUCTURE_TYPE_PIPELINE_DYNAMIC_STATE_CREATE_INFO};
    dys.dynamicStateCount = 2; dys.pDynamicStates = dyn;
    VkPushConstantRange pcr{VK_SHADER_STAGE_VERTEX_BIT, 0, 128};
    VkPipelineLayoutCreateInfo pli{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    pli.pushConstantRangeCount = 1; pli.pPushConstantRanges = &pcr;
    r = vkCreatePipelineLayout(g.dev, &pli, nullptr, &g.pl);
    if (r != VK_SUCCESS) return vkErr("pipeline layout", r);
    VkGraphicsPipelineCreateInfo gp{VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO};
    gp.stageCount = 2; gp.pStages = st;
    gp.pVertexInputState = &vi; gp.pInputAssemblyState = &ia; gp.pViewportState = &vp;
    gp.pRasterizationState = &rs; gp.pMultisampleState = &ms; gp.pDepthStencilState = &ds;
    gp.pColorBlendState = &cbs; gp.pDynamicState = &dys;
    gp.layout = g.pl; gp.renderPass = g.rp; gp.subpass = 0;
    r = vkCreateGraphicsPipelines(g.dev, VK_NULL_HANDLE, 1, &gp, nullptr, &g.pipe);
    vkDestroyShaderModule(g.dev, vs, nullptr);
    vkDestroyShaderModule(g.dev, fs, nullptr);
    if (r != VK_SUCCESS) return vkErr("vkCreateGraphicsPipelines", r);

    // vertices del cubo
    std::vector<float> d;
    const float sq[4][2] = {{-1, -1}, {1, -1}, {1, 1}, {-1, 1}};
    const int tri[6] = {0, 1, 2, 0, 2, 3};
    for (int a = 0; a < 3; a++)
        for (int s = -1; s <= 1; s += 2)
            for (int q : tri) {
                float p[3] = {0, 0, 0}, n[3] = {0, 0, 0};
                int u = (a + 1) % 3, v = (a + 2) % 3;
                p[a] = 0.5f * s; p[u] = 0.5f * sq[q][0]; p[v] = 0.5f * sq[q][1];
                n[a] = (float) s;
                d.insert(d.end(), {p[0], p[1], p[2], n[0], n[1], n[2]});
            }
    VkBufferCreateInfo bi{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
    bi.size = d.size() * sizeof(float); bi.usage = VK_BUFFER_USAGE_VERTEX_BUFFER_BIT;
    bi.sharingMode = VK_SHARING_MODE_EXCLUSIVE;
    r = vkCreateBuffer(g.dev, &bi, nullptr, &g.vb);
    if (r != VK_SUCCESS) return vkErr("vertex buffer", r);
    VkMemoryRequirements mr;
    vkGetBufferMemoryRequirements(g.dev, g.vb, &mr);
    VkMemoryAllocateInfo mai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
    mai.allocationSize = mr.size;
    mai.memoryTypeIndex = memType(mr.memoryTypeBits, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
    if (mai.memoryTypeIndex == 0xFFFFFFFFu) return "sin memoria visible para vertices";
    r = vkAllocateMemory(g.dev, &mai, nullptr, &g.vbMem);
    if (r != VK_SUCCESS) return vkErr("vertex memory", r);
    vkBindBufferMemory(g.dev, g.vb, g.vbMem, 0);
    void* map = nullptr;
    vkMapMemory(g.dev, g.vbMem, 0, bi.size, 0, &map);
    std::memcpy(map, d.data(), bi.size);
    vkUnmapMemory(g.dev, g.vbMem);

    // comandos y sincronizacion
    VkCommandPoolCreateInfo pci{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
    pci.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT; pci.queueFamilyIndex = g.qf;
    r = vkCreateCommandPool(g.dev, &pci, nullptr, &g.pool);
    if (r != VK_SUCCESS) return vkErr("command pool", r);
    VkCommandBufferAllocateInfo cai{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
    cai.commandPool = g.pool; cai.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY; cai.commandBufferCount = 1;
    r = vkAllocateCommandBuffers(g.dev, &cai, &g.cb);
    if (r != VK_SUCCESS) return vkErr("command buffer", r);
    VkSemaphoreCreateInfo si{VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO};
    r = vkCreateSemaphore(g.dev, &si, nullptr, &g.semAcq);
    if (r != VK_SUCCESS) return vkErr("semaphore", r);
    VkFenceCreateInfo fi{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
    fi.flags = VK_FENCE_CREATE_SIGNALED_BIT;
    r = vkCreateFence(g.dev, &fi, nullptr, &g.fence);
    if (r != VK_SUCCESS) return vkErr("fence", r);
    return "";
}

}  // namespace

extern "C" JNIEXPORT jstring JNICALL
Java_com_ytloader_clawd3d_VulkanStage_nInit(JNIEnv* env, jclass, jobject surface, jfloatArray boxes) {
    destroyAll();
    std::string name;
    std::string err = init(env, surface, boxes, name);
    if (!err.empty()) {
        LOG("init fallo: %s", err.c_str());
        destroyAll();
        return env->NewStringUTF(("ERR:" + err).c_str());
    }
    LOG("Vulkan listo en %s", name.c_str());
    return env->NewStringUTF(("OK:" + name).c_str());
}

extern "C" JNIEXPORT jboolean JNICALL
Java_com_ytloader_clawd3d_VulkanStage_nFrame(JNIEnv*, jclass, jfloat rx, jfloat ry, jint count) {
    if (!g.dev || !g.sc) return JNI_FALSE;
    vkWaitForFences(g.dev, 1, &g.fence, VK_TRUE, UINT64_MAX);
    uint32_t idx = 0;
    VkResult r = vkAcquireNextImageKHR(g.dev, g.sc, UINT64_MAX, g.semAcq, VK_NULL_HANDLE, &idx);
    if (r == VK_ERROR_OUT_OF_DATE_KHR) {
        destroySwapchain();
        return createSwapchain().empty() ? JNI_TRUE : JNI_FALSE;
    }
    if (r != VK_SUCCESS && r != VK_SUBOPTIMAL_KHR) return JNI_FALSE;
    vkResetFences(g.dev, 1, &g.fence);
    vkResetCommandBuffer(g.cb, 0);

    VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    bi.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
    vkBeginCommandBuffer(g.cb, &bi);
    VkClearValue cv[2];
    cv[0].color = {{0.122f, 0.118f, 0.114f, 1.f}};
    cv[1].depthStencil = {1.f, 0};
    VkRenderPassBeginInfo rb{VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO};
    rb.renderPass = g.rp; rb.framebuffer = g.fbs[idx];
    rb.renderArea = {{0, 0}, g.ext};
    rb.clearValueCount = 2; rb.pClearValues = cv;
    vkCmdBeginRenderPass(g.cb, &rb, VK_SUBPASS_CONTENTS_INLINE);
    vkCmdBindPipeline(g.cb, VK_PIPELINE_BIND_POINT_GRAPHICS, g.pipe);
    VkViewport vpt{0, 0, (float) g.ext.width, (float) g.ext.height, 0.f, 1.f};
    VkRect2D sc{{0, 0}, g.ext};
    vkCmdSetViewport(g.cb, 0, 1, &vpt);
    vkCmdSetScissor(g.cb, 0, 1, &sc);
    VkDeviceSize off = 0;
    vkCmdBindVertexBuffers(g.cb, 0, 1, &g.vb, &off);

    int n = count < 1 ? 1 : count;
    float aspect = (float) g.ext.width / (float) g.ext.height;
    Mat vp = mul(perspective(45.f, aspect, 0.1f, 300.f), translate(0, 0, -camZ(n, aspect)));
    Mat R = mul(rotX(rx), rotY(ry));
    int c = cols(n), rw = rows(n);
    int nb = (int) g.boxes.size() / 9;
    for (int i = 0; i < n; i++) {
        float gx = ((i % c) - (c - 1) / 2.f) * SPACING;
        float gy = ((rw - 1) / 2.f - (i / c)) * SPACING;
        Mat vpw = mul(vp, mul(translate(gx, gy, 0), R));
        for (int b = 0; b < nb; b++) {
            const float* bx = &g.boxes[b * 9];
            Mat mvp = mul(vpw, mul(translate(bx[0], bx[1], bx[2]), scale(bx[3], bx[4], bx[5])));
            float pc[32];
            std::memcpy(pc, mvp.m, 64);
            pc[16] = R.m[0]; pc[17] = R.m[1]; pc[18] = R.m[2]; pc[19] = 0;
            pc[20] = R.m[4]; pc[21] = R.m[5]; pc[22] = R.m[6]; pc[23] = 0;
            pc[24] = R.m[8]; pc[25] = R.m[9]; pc[26] = R.m[10]; pc[27] = 0;
            pc[28] = bx[6]; pc[29] = bx[7]; pc[30] = bx[8]; pc[31] = 1;
            vkCmdPushConstants(g.cb, g.pl, VK_SHADER_STAGE_VERTEX_BIT, 0, 128, pc);
            vkCmdDraw(g.cb, 36, 1, 0, 0);
        }
    }
    vkCmdEndRenderPass(g.cb);
    vkEndCommandBuffer(g.cb);

    VkPipelineStageFlags wait = VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT;
    VkSubmitInfo sub{VK_STRUCTURE_TYPE_SUBMIT_INFO};
    sub.waitSemaphoreCount = 1; sub.pWaitSemaphores = &g.semAcq; sub.pWaitDstStageMask = &wait;
    sub.commandBufferCount = 1; sub.pCommandBuffers = &g.cb;
    sub.signalSemaphoreCount = 1; sub.pSignalSemaphores = &g.semRen[idx];
    if (vkQueueSubmit(g.q, 1, &sub, g.fence) != VK_SUCCESS) return JNI_FALSE;

    VkPresentInfoKHR pi{VK_STRUCTURE_TYPE_PRESENT_INFO_KHR};
    pi.waitSemaphoreCount = 1; pi.pWaitSemaphores = &g.semRen[idx];
    pi.swapchainCount = 1; pi.pSwapchains = &g.sc; pi.pImageIndices = &idx;
    r = vkQueuePresentKHR(g.q, &pi);
    if (r == VK_ERROR_OUT_OF_DATE_KHR || r == VK_SUBOPTIMAL_KHR) {
        destroySwapchain();
        return createSwapchain().empty() ? JNI_TRUE : JNI_FALSE;
    }
    return r == VK_SUCCESS ? JNI_TRUE : JNI_FALSE;
}

extern "C" JNIEXPORT void JNICALL
Java_com_ytloader_clawd3d_VulkanStage_nDestroy(JNIEnv*, jclass) { destroyAll(); }
