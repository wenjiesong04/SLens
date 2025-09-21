<script setup lang="ts">
import { ref } from 'vue'
const imgUrl = ref('')

const onSuccess = (res:any) => {
  if (res?.code === 200) {
    imgUrl.value = res.data.url   // 比如 /slens/media/xxxx.png
  } else {
    console.error(res)
  }
}
</script>

<template>
  <el-upload
    action="/slens/media/upload"
    :show-file-list="false"
    accept=".png,.jpg,.jpeg,.gif,.webp"
    :on-success="onSuccess"
  >
    <el-button type="primary">Upload Image</el-button>
  </el-upload>

  <img v-if="imgUrl" :src="imgUrl" style="max-width:240px; margin-top:12px; border-radius:6px;" />
</template>

<style scoped>

</style>
