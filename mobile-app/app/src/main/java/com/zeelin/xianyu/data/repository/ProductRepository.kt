package com.zeelin.xianyu.data.repository

import com.zeelin.xianyu.data.model.Product
import kotlinx.coroutines.flow.Flow
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class ProductRepository @Inject constructor(
    private val productDao: com.zeelin.xianyu.data.local.ProductDao
) {
    fun getAllProducts(): Flow<List<Product>> = productDao.getAllProducts()

    fun getProductsByAccount(accountId: String): Flow<List<Product>> =
        productDao.getProductsByAccount(accountId)

    fun getProductsByStatus(status: String): Flow<List<Product>> =
        productDao.getProductsByStatus(status)

    suspend fun getProductById(id: String): Product? = productDao.getProductById(id)

    suspend fun getUnsyncedProducts(): List<Product> = productDao.getUnsyncedProducts()

    suspend fun insertProduct(product: Product) = productDao.insertProduct(product)

    suspend fun insertProducts(products: List<Product>) = productDao.insertProducts(products)

    suspend fun updateProduct(product: Product) = productDao.updateProduct(product)

    suspend fun markAsSynced(id: String) = productDao.markAsSynced(id)

    suspend fun deleteProduct(product: Product) = productDao.deleteProduct(product)
}
